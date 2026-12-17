"""The whole workflow through all four Lambda entry points, in memory."""
import json
import uuid

from ai.handler import handler as ai
from allocation.handler import handler as simulate
from common.auth import issue_token
from common.demo_users import DEMO_USERS
from common import repo
from core.handler import handler as core
from core.ops_handler import handler as ops
from conftest import example, new_request, seed_inventory


def send(lambda_handler, method, path, body=None, user="USR-3001", key=None):
    headers = {"Authorization": f"Bearer {issue_token(DEMO_USERS[user])}"}
    if key is not None:
        headers["Idempotency-Key"] = key
    response = lambda_handler({"httpMethod": method, "path": f"/api/v1{path}", "headers": headers,
                               "body": json.dumps(body) if body is not None else None,
                               "queryStringParameters": None})
    return response["statusCode"], json.loads(response["body"])


def test_full_workflow(monkeypatch):
    monkeypatch.setenv("AI_MODE", "mock")
    seed_inventory(blankets=10)

    status, body = send(ai, "POST", "/ai/extract", {"description": "12 people without blankets", "language": "en"}, "USR-1001")
    assert status == 200 and body["data"]["source"] == "BEDROCK"

    rid = new_request(items=[{"resource_type": "BLANKETS", "quantity_requested": 15}])[1]["data"]["request_id"]
    assert send(simulate, "POST", "/allocations/simulate", {"solver_mode": "GREEDY"})[1]["data"]["allocations"] == []
    send(core, "PATCH", f"/requests/{rid}/verification", {"decision": "APPROVE", "version": 1})

    status, body = send(simulate, "POST", "/allocations/simulate", {"solver_mode": "HYBRID"})
    plan = body["data"]
    assert status == 200 and plan["allocations"][0]["quantity"] == 10 and plan["unmet"][0]["quantity"] == 5
    assert repo.get_inventory("INV-0001")["quantity_available"] == 10  # simulate wrote nothing

    commit_body = {"solver_used": plan["solver_used"], "fallback_used": plan["fallback_used"], "lines": plan["allocations"]}
    status, body = send(core, "POST", "/allocations/commit", commit_body, key=str(uuid.uuid4()))
    assert status == 201, body
    allocation_id = body["data"]["allocation_id"]
    assert repo.get_inventory("INV-0001")["quantity_available"] == 0
    assert repo.get_request(rid)["status"] == "PARTIALLY_FULFILLED"

    delivery = {"allocation_id": allocation_id, "request_id": rid, "depot_id": "DEP-0001", "volunteer_id": "USR-4001"}
    key = str(uuid.uuid4())
    status, body = send(ops, "POST", "/deliveries", delivery, key=key)
    assert status == 201 and body["data"]["items"] == [{"resource_type": "BLANKETS", "quantity": 10}]
    assert send(ops, "POST", "/deliveries", delivery, key=key) == (201, body)
    assert send(ops, "POST", "/deliveries", delivery, key=str(uuid.uuid4()))[1]["error"]["code"] == "ALREADY_EXISTS"
    did = body["data"]["delivery_id"]

    path = f"/deliveries/{did}/status"
    assert send(ops, "PATCH", path, {"status": "PICKED_UP"}, "USR-4001")[1]["error"]["code"] == "INVALID_TRANSITION"
    assert send(ops, "PATCH", path, {"status": "ACCEPTED"}, "USR-4002")[0] == 403
    for step in ("ACCEPTED", "PICKED_UP", "IN_TRANSIT"):
        assert send(ops, "PATCH", path, {"status": step}, "USR-4001")[0] == 200
    assert send(ops, "PATCH", path, {"status": "DELIVERED"}, "USR-4001")[1]["error"]["code"] == "VALIDATION_ERROR"
    status, body = send(ops, "PATCH", path, {"status": "DELIVERED", "proof_key": "proof/USR-4001/a.jpg"}, "USR-4001")
    assert status == 200 and body["data"]["status"] == "DELIVERED"
    request = repo.get_request(rid)
    assert request["items"][0]["quantity_delivered"] == 10 and request["status"] == "PARTIALLY_FULFILLED"

    assert send(ops, "GET", f"/deliveries/{did}", user="USR-4002")[0] == 403
    assert send(ops, "GET", "/deliveries", user="USR-4001")[1]["data"]["count"] == 1
    status, body = send(ops, "GET", "/analytics/summary")
    assert status == 200 and body["data"]["requests"]["total"] == 1
    status, body = send(ops, "GET", "/map/markers")
    assert status == 200 and {m["kind"] for m in body["data"]["markers"]} >= {"REQUEST", "DEPOT", "DELIVERY"}
    actions = [a["action"] for a in send(core, "GET", "/audit")[1]["data"]["items"]]
    assert {"REQUEST_CREATED", "REQUEST_APPROVED", "ALLOCATION_COMMITTED", "DELIVERY_ASSIGNED",
            "DELIVERY_STATUS_CHANGED"} <= set(actions)


def test_unauthenticated_ops_call_is_401():
    response = ops({"httpMethod": "GET", "path": "/api/v1/deliveries", "headers": {}})
    assert response["statusCode"] == 401
