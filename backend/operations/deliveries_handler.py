"""Delivery endpoints (architecture section 7.9). Owner: Maps-Ops.

POST   /api/v1/deliveries              NGO, needs Idempotency-Key
GET    /api/v1/deliveries              NGO (all), VOLUNTEER (own)
GET    /api/v1/deliveries/{id}         NGO, VOLUNTEER (own)
PATCH  /api/v1/deliveries/{id}/status  VOLUNTEER (own)

Each function is a Lambda proxy handler: `create_delivery(event, context=None, deps=None)`.
JWT verification is Backend's (`deps.get_caller`); role and ownership checks are repeated here so a
handler is never safe only by routing. Business rules live in delivery_rules.py.
"""
from __future__ import annotations

from common.enums import AUDIT_ACTION, DELIVERY_STATUS, ROLE
from operations import delivery_rules as rules
from operations.delivery_rules import FORBIDDEN, VALIDATION_ERROR, RuleError
from operations.deps import Deps, RepoConflict, RepoDuplicate, RepoStaleVersion
from operations.http_utils import endpoint, headers, json_body, require_role

NOT_FOUND = "NOT_FOUND"
ALREADY_EXISTS = "ALREADY_EXISTS"
INVALID_TRANSITION = rules.INVALID_TRANSITION
STALE_VERSION = "STALE_VERSION"


# --------------------------------------------------------------------------- helpers

_endpoint = endpoint
_require_role = require_role
_headers = headers
_body = json_body


def _path_id(event: dict) -> str:
    return rules.validate_delivery_id((event.get("pathParameters") or {}).get("id"))


def _not_found(what: str, field: str, value: str) -> RuleError:
    return RuleError(NOT_FOUND, f"{what} not found.", [{"field": field, "issue": f"{value} does not exist"}])


# --------------------------------------------------------------------------- POST /deliveries

@_endpoint
def create_delivery(event: dict, caller: dict, deps: Deps):
    _require_role(caller, ROLE.NGO)
    key = rules.validate_idempotency_key(_headers(event))
    clean = rules.validate_create_payload(_body(event))
    digest = rules.payload_hash(clean)

    stored = deps.idempotency_get(caller["user_id"], key)
    if stored is not None:
        if stored["request_hash"] != digest:
            raise RuleError(VALIDATION_ERROR, "This Idempotency-Key was already used with a different request.",
                            [{"field": "Idempotency-Key", "issue": "reused with a different payload"}])
        return deps.ok(stored["response"]["data"], stored["response"]["status"])

    allocation = deps.get_allocation(clean["allocation_id"])
    if allocation is None:
        raise _not_found("Allocation", "allocation_id", clean["allocation_id"])
    request = deps.get_request(clean["request_id"])
    if request is None:
        raise _not_found("Request", "request_id", clean["request_id"])
    depot = deps.get_depot(clean["depot_id"])
    if depot is None:
        raise _not_found("Depot", "depot_id", clean["depot_id"])
    volunteer = deps.get_user(clean["volunteer_id"])
    if volunteer is None or volunteer.get("role") != ROLE.VOLUNTEER:
        raise RuleError(VALIDATION_ERROR, "volunteer_id must be a volunteer account.",
                        [{"field": "volunteer_id", "issue": "not a volunteer"}])

    items = rules.build_items_from_allocation(allocation, clean["request_id"], clean["depot_id"])

    if deps.find_delivery(clean["allocation_id"], clean["request_id"], clean["depot_id"]) is not None:
        raise RuleError(ALREADY_EXISTS, "A delivery already exists for this allocation, request and depot.")

    now = deps.now()
    location = request["location"]
    delivery = {
        "delivery_id": deps.next_id("DEL"),
        "allocation_id": clean["allocation_id"],
        "request_id": clean["request_id"],
        "volunteer_id": clean["volunteer_id"],
        "depot_id": clean["depot_id"],
        "pickup_location": {"lat": depot["lat"], "lng": depot["lng"]},
        "drop_location": {"lat": location["lat"], "lng": location["lng"], "address": location.get("address", "")},
        "items": items,
        "status": rules.INITIAL_STATUS,
        "status_history": [rules.build_history_entry(rules.INITIAL_STATUS, caller["user_id"], now)],
        "proof": None,
        "notes": clean["notes"],
        "created_at": now,
        "updated_at": now,
    }
    audit = deps.make_audit(
        actor=caller, action=AUDIT_ACTION.DELIVERY_ASSIGNED, entity_type="DELIVERY",
        entity_id=delivery["delivery_id"],
        details={"allocation_id": clean["allocation_id"], "request_id": clean["request_id"],
                 "volunteer_id": clean["volunteer_id"], "depot_id": clean["depot_id"]},
    )
    idem = {"user_id": caller["user_id"], "key": key, "request_hash": digest,
            "response": {"status": 201, "data": delivery}}
    try:
        deps.create_delivery(delivery, audit, idem)
    except RepoDuplicate:
        raise RuleError(ALREADY_EXISTS, "A delivery already exists for this allocation, request and depot.") from None
    return deps.ok(delivery, 201)


# --------------------------------------------------------------------------- GET /deliveries

@_endpoint
def list_deliveries(event: dict, caller: dict, deps: Deps):
    _require_role(caller, ROLE.NGO, ROLE.VOLUNTEER)
    query = rules.validate_list_query(event.get("queryStringParameters"), caller["role"], caller["user_id"])
    items = deps.list_deliveries(status=query["status"], volunteer_id=query["volunteer_id"], limit=query["limit"])
    items = sorted(items, key=lambda d: (d["created_at"], d["delivery_id"]), reverse=True)[: query["limit"]]
    return deps.ok({"items": items, "count": len(items)})


# --------------------------------------------------------------------------- GET /deliveries/{id}

@_endpoint
def get_delivery(event: dict, caller: dict, deps: Deps):
    _require_role(caller, ROLE.NGO, ROLE.VOLUNTEER)
    delivery = deps.get_delivery(_path_id(event))
    if delivery is None:
        raise _not_found("Delivery", "id", (event.get("pathParameters") or {}).get("id"))
    if caller["role"] == ROLE.VOLUNTEER and delivery["volunteer_id"] != caller["user_id"]:
        raise RuleError(FORBIDDEN, "This delivery is assigned to another volunteer.")
    proof = delivery.get("proof")
    return deps.ok({**delivery, "proof_url": deps.presign_get(proof["s3_key"]) if proof else None})


# --------------------------------------------------------------------------- PATCH /deliveries/{id}/status

@_endpoint
def update_delivery_status(event: dict, caller: dict, deps: Deps):
    _require_role(caller, ROLE.VOLUNTEER)
    delivery_id = _path_id(event)
    body = rules.validate_status_body(_body(event))
    delivery = deps.get_delivery(delivery_id)
    if delivery is None:
        raise _not_found("Delivery", "id", delivery_id)

    update = rules.validate_status_update(
        delivery, body.get("status"), caller["user_id"], proof_key=body.get("proof_key"), notes=body.get("notes"),
    )
    previous = delivery["status"]
    updated = rules.apply_status_update(delivery, update, caller["user_id"], deps.now())
    audit = deps.make_audit(
        actor=caller, action=AUDIT_ACTION.DELIVERY_STATUS_CHANGED, entity_type="DELIVERY", entity_id=delivery_id,
        details={"from": previous, "to": update["status"], "request_id": delivery["request_id"]},
    )
    try:
        if update["status"] == DELIVERY_STATUS.DELIVERED:
            deps.record_delivery_tx(updated, previous, delivery["request_id"], delivery["items"], audit)
        else:
            deps.update_delivery_status(updated, previous, audit)
    except RepoConflict:
        # Someone moved this delivery between our read and our conditional write (decision 4).
        raise RuleError(INVALID_TRANSITION, "The delivery status changed while you were updating it. Reload and try again.") from None
    except RepoStaleVersion:
        raise RuleError(STALE_VERSION, "The request was updated by someone else. Please try again.") from None
    return deps.ok(updated)
