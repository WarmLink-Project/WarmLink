"""Relief requests and NGO verification (section 7.5)."""
import re

from common import audit, idempotency, repo
from common.auth import require_roles
from common.enums import AuditAction, RequestStatus, Role, Severity, VerificationDecision
from common.errors import Forbidden, InvalidState, NotFound, StaleVersion, ValidationFailed
from common.ids import next_id
from common.responses import success
from common.storage import view_url
from common.store import TransactionFailed
from common.timeutil import now
from common.validation import check_id, listing, parse_body, query_choice


@require_roles(Role.REQUESTER)
def create(event, user):
    body = parse_body(event, "request.schema.json#/$defs/create")
    types = [item["resource_type"] for item in body["items"]]
    if len(types) != len(set(types)):
        raise ValidationFailed(details=[{"field": "items", "issue": "resource_type must be distinct"}])
    prefix = re.escape(f"evidence/{user['user_id']}/")
    if not all(re.fullmatch(prefix + r"[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)", k) for k in body["image_keys"]):
        raise ValidationFailed(details=[{"field": "image_keys", "issue": "must be your own evidence uploads"}])

    def build():
        stamp = now()
        request = {
            **body,
            "request_id": next_id("REQ"),
            "requester_id": user["user_id"],
            "beneficiaries": int(body["beneficiaries"]),
            "items": [{"resource_type": i["resource_type"], "quantity_requested": int(i["quantity_requested"]),
                       "quantity_allocated": 0, "quantity_delivered": 0} for i in body["items"]],
            "status": RequestStatus.PENDING_VERIFICATION.value,
            "verification": None, "approved_at": None, "version": 1,
            "created_at": stamp, "updated_at": stamp,
        }
        log = audit.entry(user, AuditAction.REQUEST_CREATED, "REQUEST", request["request_id"])
        return request, "Request submitted", [repo.new_request_put(request), log]

    return idempotency.create(event, user, body, build)


@require_roles(Role.REQUESTER, Role.NGO)
def list_(event, user):
    status = query_choice(event, "status", RequestStatus)
    severity = query_choice(event, "severity", Severity)

    if user["role"] == Role.REQUESTER:
        items = repo.list_requests(requester_id=user["user_id"])
    else:
        items = repo.list_requests_by_status([status]) if status else repo.list_requests()
    items = [i for i in items
             if (status is None or i["status"] == status) and (severity is None or i["severity"] == severity)]
    return success(listing(event, items))


def _load(event) -> dict:
    request = repo.get_request(check_id(event["path_params"]["id"], "REQ"))
    if request is None:
        raise NotFound("Request not found")
    return request


@require_roles(Role.REQUESTER, Role.NGO)
def get(event, user):
    request = _load(event)
    if user["role"] == Role.REQUESTER and request["requester_id"] != user["user_id"]:
        raise Forbidden()
    return success({**request, "image_urls": [view_url(k) for k in request["image_keys"]]})


@require_roles(Role.NGO)
def verify(event, user):
    body = parse_body(event, "request.schema.json#/$defs/verification")
    request = _load(event)
    if request["version"] != body["version"]:
        raise StaleVersion()
    if request["status"] != RequestStatus.PENDING_VERIFICATION:
        raise InvalidState("Only a pending request can be verified")

    approve = body["decision"] == VerificationDecision.APPROVE
    stamp = now()
    reason = (body.get("reason") or "").strip() or None
    if not approve and (reason is None or len(reason) < 3):
        raise ValidationFailed(details=[{"field": "reason", "issue": "3 to 500 characters are required to reject"}])
    updated = {
        **request,
        "status": (RequestStatus.APPROVED if approve else RequestStatus.REJECTED).value,
        "severity": body.get("severity", request["severity"]),
        "verification": {"decision": body["decision"], "verified_by": user["user_id"],
                         "reason": reason, "decided_at": stamp},
        "approved_at": stamp if approve else None,
        "version": request["version"] + 1,
        "updated_at": stamp,
    }
    action = AuditAction.REQUEST_APPROVED if approve else AuditAction.REQUEST_REJECTED
    log = audit.entry(user, action, "REQUEST", request["request_id"],
                      {"severity_from": request["severity"], "severity_to": updated["severity"]})
    try:
        repo.update_request_tx(updated, request["version"], RequestStatus.PENDING_VERIFICATION, [log])
    except TransactionFailed:
        raise StaleVersion() from None
    return success(updated, "Request approved" if approve else "Request rejected")


ROUTES = {
    "POST /api/v1/requests": create,
    "GET /api/v1/requests": list_,
    "GET /api/v1/requests/{id}": get,
    "PATCH /api/v1/requests/{id}/verification": verify,
}
