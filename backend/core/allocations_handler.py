"""Allocation commit and reads (section 7.8). Simulation belongs to AI-Allocation and writes nothing."""
from common import audit, idempotency, repo
from common.auth import require_roles
from common.enums import (AllocationStatus, AuditAction, RequestStatus, ResourceType, Role,
                          SolverUsed)
from common.errors import (InsufficientInventory, InvalidState, NotFound, StaleVersion,
                           ValidationFailed)
from common.ids import next_id
from common.responses import success
from common.timeutil import now
from common.validation import check_id, listing, parse_body

ELIGIBLE = (RequestStatus.APPROVED, RequestStatus.PARTIALLY_FULFILLED)
ID = {"type": "string", "pattern": "^(REQ|INV)-[0-9]{4}$"}
LINE = {
    "type": "object", "additionalProperties": False,
    "required": ["request_id", "resource_type", "inventory_id", "quantity", "priority_score"],
    "properties": {
        "request_id": ID, "inventory_id": ID, "resource_type": {"enum": [t.value for t in ResourceType]},
        "quantity": {"type": "integer", "minimum": 1, "maximum": 100000},
        "priority_score": {"type": "number", "minimum": 0, "maximum": 100},
        "explanation": {"type": ["string", "null"], "maxLength": 400},
        # Present in simulate output; ignored here (the server derives them).
        "depot_id": {"type": "string"}, "rank": {"type": "integer"},
    },
}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["solver_used", "fallback_used", "lines"],
    "properties": {"solver_used": {"enum": [s.value for s in SolverUsed]}, "fallback_used": {"type": "boolean"},
                   "lines": {"type": "array", "minItems": 1, "maxItems": 40, "items": LINE}},
}


def _engine_errors(lines, requests, inventory) -> list:
    """AI-Allocation's validator, once delivered. The checks in _plan apply either way."""
    try:
        from allocation.validator import validate_lines
    except ModuleNotFoundError as exc:
        if exc.name not in ("allocation", "allocation.validator"):
            raise
        return []
    remaining = [{**r, "items": [
        {"resource_type": i["resource_type"], "quantity_remaining": i["quantity_requested"] - i["quantity_allocated"]}
        for i in r["items"]]} for r in requests]
    return validate_lines(lines, remaining, inventory)


def _plan(lines: list):
    """Check lines against current state. Returns (requests, inventory, decrements, allocated)."""
    requests, inventory, decrements, allocated = {}, {}, {}, {}
    for line in lines:
        request_id, inventory_id, resource = line["request_id"], line["inventory_id"], line["resource_type"]
        request = requests.get(request_id) or repo.get_request(request_id)
        if request is None:
            raise NotFound(f"{request_id} not found")
        if request["status"] not in ELIGIBLE:
            raise InvalidState(f"{request_id} is not open for allocation")
        record = inventory.get(inventory_id) or repo.get_inventory(inventory_id)
        if record is None:
            raise NotFound(f"{inventory_id} not found")
        if record["resource_type"] != resource or resource not in {i["resource_type"] for i in request["items"]}:
            raise ValidationFailed(f"{resource} does not match {inventory_id} and {request_id}")
        requests[request_id], inventory[inventory_id] = request, record
        quantity = int(line["quantity"])
        decrements[inventory_id] = decrements.get(inventory_id, 0) + quantity
        allocated[request_id, resource] = allocated.get((request_id, resource), 0) + quantity

    for (request_id, resource), quantity in allocated.items():
        item = next(i for i in requests[request_id]["items"] if i["resource_type"] == resource)
        if quantity > item["quantity_requested"] - item["quantity_allocated"]:
            raise InvalidState(f"{request_id} needs less {resource} than this plan allocates")
    for inventory_id, quantity in decrements.items():
        if quantity > inventory[inventory_id]["quantity_available"]:
            raise InsufficientInventory(f"Not enough stock in {inventory_id}")
    return requests, inventory, decrements, allocated


@require_roles(Role.NGO)
def commit(event, user):
    body = parse_body(event, SCHEMA)
    stock_operations = 0

    def build():
        nonlocal stock_operations
        requests, inventory, decrements, allocated = _plan(body["lines"])
        if errors := _engine_errors(body["lines"], list(requests.values()), list(inventory.values())):
            raise ValidationFailed("; ".join(errors[:5]))
        stock_operations = len(decrements)
        stamp = now()
        updates = []
        for request_id, request in requests.items():
            items = [{**i, "quantity_allocated": i["quantity_allocated"] + allocated.get((request_id, i["resource_type"]), 0)}
                     for i in request["items"]]
            full = all(i["quantity_allocated"] >= i["quantity_requested"] for i in items)
            status = RequestStatus.ALLOCATED if full else RequestStatus.PARTIALLY_FULFILLED
            updates.append({**request, "items": items, "status": status.value, "updated_at": stamp})
        allocation = {
            "allocation_id": next_id("ALC"), "created_by": user["user_id"], "solver_used": body["solver_used"],
            "fallback_used": body["fallback_used"], "status": AllocationStatus.COMMITTED.value,
            "lines": [{
                "request_id": l["request_id"], "resource_type": l["resource_type"], "inventory_id": l["inventory_id"],
                "depot_id": inventory[l["inventory_id"]]["depot_id"], "quantity": int(l["quantity"]),
                "priority_score": l["priority_score"], "explanation": l.get("explanation"),
            } for l in body["lines"]],
            "created_at": stamp,
        }
        log = audit.entry(user, AuditAction.ALLOCATION_COMMITTED, "ALLOCATION", allocation["allocation_id"],
                          {"request_ids": sorted(requests)})
        return allocation, "Allocation committed", repo.commit_allocation_tx(allocation, updates, decrements, [log])

    def on_failure(exc):
        # Inventory operations come first in the transaction.
        if any(i < stock_operations for i in exc.failed):
            return InsufficientInventory()
        return StaleVersion()

    return idempotency.create(event, user, body, build, on_failure)


@require_roles(Role.NGO)
def list_(event, user):
    return success(listing(event, repo.list_allocations()))


@require_roles(Role.NGO)
def get(event, user):
    allocation = repo.get_allocation(check_id(event["path_params"]["id"], "ALC"))
    if allocation is None:
        raise NotFound("Allocation not found")
    return success(allocation)


ROUTES = {
    "POST /api/v1/allocations/commit": commit,
    "GET /api/v1/allocations": list_,
    "GET /api/v1/allocations/{id}": get,
}
