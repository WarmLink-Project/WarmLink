"""In-memory stand-ins for Person 2's repo, auth and responses (see operations/deps.py).

They follow the behaviour in architecture sections 7.1, 7.9 and D1/D5/D6 so handler tests mean something.
"""
from __future__ import annotations

import copy
import json
import uuid

from common.enums import ROLE
from operations.delivery_rules import RuleError
from operations.deps import Deps, RepoConflict, RepoDuplicate, RepoStaleVersion

HTTP = {
    "VALIDATION_ERROR": 400, "IDEMPOTENCY_KEY_REQUIRED": 400, "UNAUTHENTICATED": 401, "FORBIDDEN": 403,
    "NOT_FOUND": 404, "INVALID_STATE": 409, "INVALID_TRANSITION": 409, "STALE_VERSION": 409,
    "INSUFFICIENT_INVENTORY": 409, "ALREADY_EXISTS": 409, "INTERNAL_ERROR": 500,
}

NGO = {"user_id": "USR-3001", "role": ROLE.NGO}
VOL1 = {"user_id": "USR-4001", "role": ROLE.VOLUNTEER}
VOL2 = {"user_id": "USR-4002", "role": ROLE.VOLUNTEER}
DONOR = {"user_id": "USR-2001", "role": ROLE.DONOR}
REQUESTER = {"user_id": "USR-1001", "role": ROLE.REQUESTER}

KEY1 = "11111111-1111-4111-8111-111111111111"
KEY2 = "22222222-2222-4222-8222-222222222222"


class Backend:
    """Holds all tables as dicts. `hooks` lets a test inject conflicts."""

    def __init__(self):
        self.users = {u["user_id"]: {**u, "name": u["user_id"]} for u in (NGO, VOL1, VOL2, DONOR, REQUESTER)}
        self.depots = {"DEP-0001": {"depot_id": "DEP-0001", "name": "Connaught Place", "lat": 28.6315, "lng": 77.2167}}
        self.requests = {
            "REQ-0001": {
                "request_id": "REQ-0001", "status": "ALLOCATED", "version": 1,
                "requester_id": "USR-1001", "beneficiaries": 12, "severity": "HIGH",
                "location": {"lat": 28.6562, "lng": 77.2410, "address": "Old Delhi", "area_label": "Old Delhi"},
                "items": [
                    {"resource_type": "BLANKETS", "quantity_requested": 12, "quantity_allocated": 12, "quantity_delivered": 0},
                    {"resource_type": "FOOD", "quantity_requested": 5, "quantity_allocated": 5, "quantity_delivered": 0},
                ],
            },
        }
        self.allocations = {
            "ALC-0001": {"allocation_id": "ALC-0001", "lines": [
                {"request_id": "REQ-0001", "resource_type": "BLANKETS", "inventory_id": "INV-0001", "depot_id": "DEP-0001", "quantity": 12},
                {"request_id": "REQ-0001", "resource_type": "FOOD", "inventory_id": "INV-0003", "depot_id": "DEP-0001", "quantity": 5},
            ]},
        }
        self.inventory: list[dict] = []
        self.donations: list[dict] = []
        self.deliveries: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.idem: dict[tuple, dict] = {}
        self.counter = 0
        self.clock = 0
        self.write_count = 0
        self.stale_next_tx = False          # make the next record_delivery_tx hit a version conflict
        self.before_write = None            # callable(backend) run just before a conditional write

    # -- time and ids
    def now(self):
        self.clock += 1
        return f"2026-12-18T11:{self.clock // 60:02d}:{self.clock % 60:02d}Z"

    def next_id(self, prefix):
        self.counter += 1
        return f"{prefix}-{self.counter:04d}"


def make_deps(b: Backend) -> Deps:
    def get_caller(event):
        caller = event.get("test_caller")
        if not caller:
            raise RuleError("UNAUTHENTICATED", "Missing or invalid token.")
        return caller

    def ok(data, status=200):
        return {"statusCode": status, "body": json.dumps({"success": True, "data": data, "message": "Success"})}

    def error(code, message, details=None):
        err = {"code": code, "message": message}
        if details:
            err["details"] = details
        return {"statusCode": HTTP[code], "body": json.dumps({"success": False, "error": err})}

    def make_audit(actor, action, entity_type, entity_id, details):
        return {"audit_id": f"AUD-{len(b.audit) + 1:04d}", "actor_id": actor["user_id"], "actor_role": actor["role"],
                "action": action, "entity_type": entity_type, "entity_id": entity_id, "details": details}

    def list_deliveries(status=None, volunteer_id=None, limit=50):
        out = [d for d in b.deliveries.values()
               if (status is None or d["status"] == status) and (volunteer_id is None or d["volunteer_id"] == volunteer_id)]
        return copy.deepcopy(out)[:limit]

    def find_delivery(allocation_id, request_id, depot_id):
        for d in b.deliveries.values():
            if (d["allocation_id"], d["request_id"], d["depot_id"]) == (allocation_id, request_id, depot_id):
                return copy.deepcopy(d)
        return None

    def idempotency_get(user_id, key):
        return copy.deepcopy(b.idem.get((user_id, key)))

    def create_delivery(delivery, audit, idem):
        if delivery["delivery_id"] in b.deliveries:
            raise RepoDuplicate()
        b.deliveries[delivery["delivery_id"]] = copy.deepcopy(delivery)
        b.audit.append(audit)
        b.idem[(idem["user_id"], idem["key"])] = copy.deepcopy(idem)
        b.write_count += 1

    def _check_expected(delivery_id, expected):
        if b.before_write:
            b.before_write(b)
        if b.deliveries[delivery_id]["status"] != expected:
            raise RepoConflict()

    def update_delivery_status(delivery, expected_status, audit):
        _check_expected(delivery["delivery_id"], expected_status)
        b.deliveries[delivery["delivery_id"]] = copy.deepcopy(delivery)
        b.audit.append(audit)
        b.write_count += 1

    def record_delivery_tx(delivery, expected_status, request_id, items, audit):
        _check_expected(delivery["delivery_id"], expected_status)
        if b.stale_next_tx:
            b.stale_next_tx = False
            raise RepoStaleVersion()
        req = b.requests[request_id]
        for item in items:
            for r_item in req["items"]:
                if r_item["resource_type"] == item["resource_type"]:
                    r_item["quantity_delivered"] += item["quantity"]
        req["version"] += 1
        if all(i["quantity_delivered"] == i["quantity_requested"] for i in req["items"]):
            req["status"] = "FULFILLED"
        b.deliveries[delivery["delivery_id"]] = copy.deepcopy(delivery)
        b.audit.append(audit)
        b.write_count += 1

    return Deps(
        get_caller=get_caller, ok=ok, error=error, now=b.now, next_id=b.next_id, make_audit=make_audit,
        presign_get=lambda key: f"https://example.invalid/{key}?sig=test",
        get_allocation=lambda i: copy.deepcopy(b.allocations.get(i)),
        get_request=lambda i: copy.deepcopy(b.requests.get(i)),
        get_depot=lambda i: copy.deepcopy(b.depots.get(i)),
        get_user=lambda i: copy.deepcopy(b.users.get(i)),
        get_delivery=lambda i: copy.deepcopy(b.deliveries.get(i)),
        list_deliveries=list_deliveries, find_delivery=find_delivery, idempotency_get=idempotency_get,
        list_requests=lambda: copy.deepcopy(list(b.requests.values())),
        list_inventory=lambda: copy.deepcopy(b.inventory),
        list_donations=lambda: copy.deepcopy(b.donations),
        list_depots=lambda: copy.deepcopy(list(b.depots.values())),
        create_delivery=create_delivery, update_delivery_status=update_delivery_status,
        record_delivery_tx=record_delivery_tx,
    )


def event(caller=None, body=None, key=None, path_id=None, query=None, raw_body=None):
    e = {"headers": {}, "queryStringParameters": query, "pathParameters": {"id": path_id} if path_id else None}
    if caller:
        e["test_caller"] = caller
    if key:
        e["headers"]["Idempotency-Key"] = key
    if raw_body is not None:
        e["body"] = raw_body
    elif body is not None:
        e["body"] = json.dumps(body)
    return e


def parse(resp):
    return resp["statusCode"], json.loads(resp["body"])


def error_code(resp):
    status, body = parse(resp)
    assert body["success"] is False
    return body["error"]["code"]


NEW_BODY = {"allocation_id": "ALC-0001", "request_id": "REQ-0001", "depot_id": "DEP-0001", "volunteer_id": "USR-4001", "notes": "Gate B"}
