"""Pure delivery rules (architecture sections 6.2, 6.3, 7.9). Owner: Maps-Ops.

No AWS, no database, no clock: everything a test needs is passed in. Handlers translate
RuleError into Backend's error responses using `RuleError.code`, `.message` and `.details`.

Allowed transitions: ASSIGNED -> ACCEPTED -> PICKED_UP -> IN_TRANSIT -> DELIVERED.
No skipping, no going back.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from typing import Any, Optional

from common.enums import DELIVERY_STATUS, ROLE

# Error codes used here (all defined in section 7.1).
VALIDATION_ERROR = "VALIDATION_ERROR"
IDEMPOTENCY_KEY_REQUIRED = "IDEMPOTENCY_KEY_REQUIRED"
INVALID_TRANSITION = "INVALID_TRANSITION"
FORBIDDEN = "FORBIDDEN"

CREATE_FIELDS = ("allocation_id", "request_id", "depot_id", "volunteer_id", "notes")
STATUS_FIELDS = ("status", "proof_key", "notes")
DEFAULT_LIMIT = 50
MAX_LIMIT = 100
_DELIVERY_ID = re.compile(r"^DEL-[0-9]{4}$")

STATUS_SEQUENCE: tuple[str, ...] = (
    DELIVERY_STATUS.ASSIGNED,
    DELIVERY_STATUS.ACCEPTED,
    DELIVERY_STATUS.PICKED_UP,
    DELIVERY_STATUS.IN_TRANSIT,
    DELIVERY_STATUS.DELIVERED,
)
INITIAL_STATUS = STATUS_SEQUENCE[0]
FINAL_STATUS = STATUS_SEQUENCE[-1]
PROOF_REQUIRED_FOR = FINAL_STATUS

MAX_NOTES_LENGTH = 500
MAX_PROOF_KEY_LENGTH = 512

# Section 6.1 identifier formats.
_ID_PATTERNS = {
    "allocation_id": re.compile(r"^ALC-[0-9]{4}$"),
    "request_id": re.compile(r"^REQ-[0-9]{4}$"),
    "depot_id": re.compile(r"^DEP-[0-9]{4}$"),
    "volunteer_id": re.compile(r"^USR-[0-9]{4}$"),
}


class RuleError(Exception):
    """A business-rule failure. `code` is one of the section 7.1 error codes."""

    def __init__(self, code: str, message: str, details: Optional[list[dict]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []


def _detail(field: str, issue: str) -> list[dict]:
    return [{"field": field, "issue": issue}]


# --------------------------------------------------------------------------- transitions

def is_known_status(status: Any) -> bool:
    return isinstance(status, str) and status in STATUS_SEQUENCE


def next_status(current: str) -> Optional[str]:
    """The only status `current` may move to, or None when `current` is final (DELIVERED)."""
    if not is_known_status(current):
        raise RuleError(VALIDATION_ERROR, f"Unknown delivery status: {current!r}.", _detail("status", "unknown status"))
    index = STATUS_SEQUENCE.index(current)
    return STATUS_SEQUENCE[index + 1] if index + 1 < len(STATUS_SEQUENCE) else None


def is_valid_transition(current: str, new: str) -> bool:
    return is_known_status(current) and is_known_status(new) and next_status(current) == new


def validate_transition(current: str, new: str) -> None:
    """Raises RuleError unless `new` is exactly the next status after `current`."""
    if not is_known_status(new):
        raise RuleError(VALIDATION_ERROR, f"Unknown delivery status: {new!r}.", _detail("status", "unknown status"))
    expected = next_status(current)
    if expected is None:
        raise RuleError(INVALID_TRANSITION, f"Delivery is already {current}; no further changes are allowed.")
    if new != expected:
        raise RuleError(INVALID_TRANSITION, f"Cannot move from {current} to {new}. Next allowed status is {expected}.")


# --------------------------------------------------------------------------- proof

def proof_required(new_status: str) -> bool:
    return new_status == PROOF_REQUIRED_FOR


def proof_prefix(user_id: str) -> str:
    return f"proof/{user_id}/"


def validate_proof_key(proof_key: Any, user_id: str) -> str:
    """Key must sit under the caller's own proof/{user_id}/ prefix (section 7.9). Returns the key."""
    field = "proof_key"
    if not isinstance(proof_key, str) or not proof_key.strip():
        raise RuleError(VALIDATION_ERROR, "proof_key is required to mark a delivery as DELIVERED.", _detail(field, "required"))
    if len(proof_key) > MAX_PROOF_KEY_LENGTH:
        raise RuleError(VALIDATION_ERROR, "proof_key is too long.", _detail(field, f"must be <= {MAX_PROOF_KEY_LENGTH} characters"))
    prefix = proof_prefix(user_id)
    if not proof_key.startswith(prefix) or len(proof_key) == len(prefix):
        raise RuleError(VALIDATION_ERROR, "proof_key must point to a file you uploaded.", _detail(field, f"must start with {prefix}"))
    if ".." in proof_key.split("/"):
        raise RuleError(VALIDATION_ERROR, "proof_key is not a valid path.", _detail(field, "must not contain '..'"))
    return proof_key


def validate_notes(notes: Any) -> str:
    if notes is None:
        return ""
    if not isinstance(notes, str):
        raise RuleError(VALIDATION_ERROR, "notes must be text.", _detail("notes", "must be a string"))
    if len(notes) > MAX_NOTES_LENGTH:
        raise RuleError(VALIDATION_ERROR, "notes are too long.", _detail("notes", f"must be <= {MAX_NOTES_LENGTH} characters"))
    return notes


# --------------------------------------------------------------------------- status update

def validate_status_update(
    delivery: dict, new_status: Any, caller_id: str, proof_key: Any = None, notes: Any = None,
) -> dict:
    """Full check for PATCH /deliveries/{id}/status. Order of checks:

    1. ownership (FORBIDDEN), 2. status is a real value (VALIDATION_ERROR),
    3. exact next step (INVALID_TRANSITION), 4. proof_key for DELIVERED (VALIDATION_ERROR).

    A proof_key sent with any status other than DELIVERED is ignored, not stored.
    Returns {"status", "proof_key" or None, "notes" or None}. `notes` is None when not supplied
    so callers keep the existing notes.
    """
    if delivery.get("volunteer_id") != caller_id:
        raise RuleError(FORBIDDEN, "This delivery is assigned to another volunteer.")
    validate_transition(delivery["status"], new_status)
    checked_notes = None if notes is None else validate_notes(notes)
    key = validate_proof_key(proof_key, caller_id) if proof_required(new_status) else None
    return {"status": new_status, "proof_key": key, "notes": checked_notes}


def build_history_entry(status: str, by: str, at: str) -> dict:
    return {"status": status, "at": at, "by": by}


def apply_status_update(delivery: dict, update: dict, by: str, now: str) -> dict:
    """Returns a NEW delivery with the validated update applied (input is not modified).

    `update` is the result of validate_status_update; `now` is an ISO-8601 UTC string.
    """
    updated = copy.deepcopy(delivery)
    updated["status"] = update["status"]
    updated["status_history"] = list(updated.get("status_history", [])) + [build_history_entry(update["status"], by, now)]
    if update.get("proof_key"):
        updated["proof"] = {"s3_key": update["proof_key"], "uploaded_at": now}
    if update.get("notes") is not None:
        updated["notes"] = update["notes"]
    updated["updated_at"] = now
    return updated


# --------------------------------------------------------------------------- creation

def check_object(body: Any, allowed: tuple[str, ...]) -> dict:
    """Body must be a JSON object with no fields outside `allowed` (section 14: unknown fields rejected)."""
    if not isinstance(body, dict):
        raise RuleError(VALIDATION_ERROR, "Request body must be a JSON object.")
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        raise RuleError(VALIDATION_ERROR, "Unknown fields in request.", [{"field": f, "issue": "unknown field"} for f in unknown])
    return body


def validate_status_body(body: Any) -> dict:
    return check_object(body, STATUS_FIELDS)


def validate_delivery_id(value: Any) -> str:
    if not isinstance(value, str) or not _DELIVERY_ID.match(value):
        raise RuleError(VALIDATION_ERROR, "Invalid delivery id.", _detail("id", "format DEL-0000"))
    return value


def validate_idempotency_key(headers: dict) -> str:
    """Header names are case-insensitive. Missing -> IDEMPOTENCY_KEY_REQUIRED; not a UUID -> VALIDATION_ERROR."""
    value = next((v for k, v in (headers or {}).items() if str(k).lower() == "idempotency-key"), None)
    if value is None or not str(value).strip():
        raise RuleError(IDEMPOTENCY_KEY_REQUIRED, "The Idempotency-Key header is required.")
    try:
        return str(uuid.UUID(str(value).strip()))
    except ValueError:
        raise RuleError(VALIDATION_ERROR, "Idempotency-Key must be a UUID.", _detail("Idempotency-Key", "must be a UUID")) from None


def payload_hash(clean: dict) -> str:
    """Stable hash of the cleaned request, used to detect a reused Idempotency-Key with a different payload."""
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_list_query(params: Optional[dict], role: str, caller_id: str) -> dict:
    """Query for GET /deliveries. Volunteers are always limited to their own deliveries."""
    params = params or {}
    problems: list[dict] = []
    status = params.get("status")
    if status is not None and not is_known_status(status):
        problems.append({"field": "status", "issue": "unknown status"})
    limit = DEFAULT_LIMIT
    if params.get("limit") is not None:
        try:
            limit = int(str(params["limit"]))
            if not 1 <= limit <= MAX_LIMIT:
                raise ValueError
        except ValueError:
            problems.append({"field": "limit", "issue": f"must be an integer from 1 to {MAX_LIMIT}"})
    volunteer_id = params.get("volunteer_id")
    if volunteer_id is not None and not _ID_PATTERNS["volunteer_id"].match(str(volunteer_id)):
        problems.append({"field": "volunteer_id", "issue": "format USR-0000"})
    if problems:
        raise RuleError(VALIDATION_ERROR, "Invalid query parameters.", problems)
    if role == ROLE.VOLUNTEER:
        if volunteer_id is not None and volunteer_id != caller_id:
            raise RuleError(FORBIDDEN, "Volunteers can only list their own deliveries.")
        volunteer_id = caller_id
    return {"status": status, "volunteer_id": volunteer_id, "limit": limit}


def validate_create_payload(body: Any) -> dict:
    """Validates the POST /deliveries body shape (section 7.9). Returns the cleaned fields."""
    check_object(body, CREATE_FIELDS)
    problems: list[dict] = []
    clean: dict[str, Any] = {}
    for field, pattern in _ID_PATTERNS.items():
        value = body.get(field)
        if not isinstance(value, str) or not pattern.match(value):
            problems.append({"field": field, "issue": "required, format " + pattern.pattern})
        else:
            clean[field] = value
    try:
        clean["notes"] = validate_notes(body.get("notes"))
    except RuleError as err:
        problems.extend(err.details)
    if problems:
        raise RuleError(VALIDATION_ERROR, "Invalid delivery request.", problems)
    return clean


def build_items_from_allocation(allocation: dict, request_id: str, depot_id: str) -> list[dict]:
    """Delivery items = the allocation lines for this request and depot, summed per resource type.

    Raises VALIDATION_ERROR when the allocation has no such line (section 7.9).
    """
    totals: dict[str, int] = {}
    for line in allocation.get("lines", []):
        if line.get("request_id") == request_id and line.get("depot_id") == depot_id:
            totals[line["resource_type"]] = totals.get(line["resource_type"], 0) + int(line["quantity"])
    items = [{"resource_type": rt, "quantity": qty} for rt, qty in totals.items() if qty > 0]
    if not items:
        raise RuleError(
            VALIDATION_ERROR,
            "The allocation has no lines for that request and depot.",
            [{"field": "allocation_id", "issue": f"no lines for {request_id} at {depot_id}"}],
        )
    return items
