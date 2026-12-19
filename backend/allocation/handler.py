"""Read-only allocation simulation endpoint."""

from allocation.adapter import build_engine_input
from allocation.engine import AllocationInputError, run_allocation
from common import repo
from common.auth import require_roles
from common.enums import RequestStatus, Role, SolverMode
from common.errors import InvalidState, ValidationFailed
from common.responses import success
from common.router import router
from common.timeutil import now
from common.validation import parse_body

ELIGIBLE_STATUSES = (RequestStatus.APPROVED.value, RequestStatus.PARTIALLY_FULFILLED.value)
SIMULATE_SCHEMA = {
    "type": "object",
    "required": ["solver_mode"],
    "additionalProperties": False,
    "properties": {
        "solver_mode": {"enum": [mode.value for mode in SolverMode]},
        "request_ids": {
            "type": "array",
            "items": {"type": "string", "pattern": "^REQ-[0-9]{4}$"},
        },
    },
}


@require_roles(Role.NGO)
def simulate(event: dict, user: dict) -> dict:
    body = parse_body(event, SIMULATE_SCHEMA)
    requests = [
        request for request in repo.list_requests_by_status(list(ELIGIBLE_STATUSES))
        if request["status"] in ELIGIBLE_STATUSES
    ]
    if "request_ids" in body:
        selected = set(body["request_ids"])
        if selected.difference(request["request_id"] for request in requests):
            raise InvalidState("Requested IDs must belong to eligible requests")
        requests = [request for request in requests if request["request_id"] in selected]

    payload = build_engine_input(requests, repo.list_inventory())
    payload["solver_mode"] = body["solver_mode"]
    try:
        result = run_allocation(payload)
    except AllocationInputError as exc:
        raise ValidationFailed(details=exc.args[0]) from None

    return success(dict(result, generated_at=now()))


handler = router({"POST /api/v1/allocations/simulate": simulate})
