from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from allocation.adapter import build_engine_input
import allocation.handler as endpoint
from common.auth import issue_token
from common.demo_users import DEMO_USERS
from common.validation import validate

GENERATED_AT = "2026-12-18T12:00:00Z"
PATH = "/api/v1/allocations/simulate"


@pytest.fixture
def records():
    approved = {
        "request_id": "REQ-0001",
        "status": "APPROVED",
        "approved_at": "2026-12-18T10:00:00Z",
        "severity": "HIGH",
        "beneficiaries": 5,
        "vulnerable_groups": ["CHILDREN"],
        "location": {"lat": 28.65, "lng": 77.24, "address": "An address", "area_label": "Delhi"},
        "items": [{"resource_type": "BLANKETS", "quantity_requested": 2, "quantity_allocated": 0}],
    }
    partial = dict(approved, request_id="REQ-0002", status="PARTIALLY_FULFILLED", items=[
        {"resource_type": "BLANKETS", "quantity_requested": 3, "quantity_allocated": 3},
        {"resource_type": "FOOD", "quantity_requested": 6, "quantity_allocated": 2, "quantity_delivered": 1},
    ])
    ineligible = dict(approved, request_id="REQ-0003", status="PENDING_VERIFICATION")
    inventory = [{
        "inventory_id": "INV-0001",
        "depot_id": "DEP-0001",
        "resource_type": "FOOD",
        "location": {"lat": 28.65, "lng": 77.24},
        "quantity_available": 3,
        "version": 1,
    }]
    return [approved, partial, ineligible], inventory


@pytest.fixture
def fake_repo(monkeypatch, records):
    requests, inventory = records

    def list_requests_by_status(statuses):
        assert statuses == ["APPROVED", "PARTIALLY_FULFILLED"]
        return requests

    monkeypatch.setattr(endpoint, "repo", SimpleNamespace(
        list_requests_by_status=list_requests_by_status,
        list_inventory=lambda: inventory,
    ))
    monkeypatch.setattr(endpoint, "now", lambda: GENERATED_AT)
    monkeypatch.delenv("JWT_SECRET_PARAM", raising=False)
    monkeypatch.setenv("JWT_SECRET", "test-secret-for-local-handler-tests-only")


def invoke(body, user_id="USR-3001"):
    headers = {}
    if user_id:
        headers["Authorization"] = f"Bearer {issue_token(DEMO_USERS[user_id])}"
    response = endpoint.handler({
        "httpMethod": "POST", "path": PATH, "headers": headers,
        "body": body if isinstance(body, str) else json.dumps(body),
    })
    return response["statusCode"], json.loads(response["body"])


def test_adapter_projects_outstanding_demand(records):
    requests, inventory = records
    full = dict(requests[1], request_id="REQ-0004", items=[
        {"resource_type": "BLANKETS", "quantity_remaining": 0},
    ])
    payload = build_engine_input([requests[1], full], inventory)

    validate(payload, "allocation.input.schema.json")
    partial, = payload["requests"]
    assert partial["items"] == [{"resource_type": "FOOD", "quantity_remaining": 4}]
    assert partial["location"] == {"lat": 28.65, "lng": 77.24}
    assert "version" not in payload["inventory"][0]


def test_simulate_uses_eligible_requests_and_does_not_mutate_records(fake_repo, records):
    before = deepcopy(records)

    status, response = invoke({"solver_mode": "GREEDY"})

    assert status == 200
    assert response["success"] is True
    assert response["message"] == "Success"
    result = response["data"]
    validate(result, "allocation.output.schema.json")
    assert result["generated_at"] == GENERATED_AT
    assert {score["request_id"] for score in result["request_scores"]} == {"REQ-0001", "REQ-0002"}
    assert [(line["request_id"], line["resource_type"], line["quantity"])
            for line in result["allocations"]] == [("REQ-0002", "FOOD", 3)]
    assert {"request_id": "REQ-0002", "resource_type": "FOOD", "quantity": 1} in result["unmet"]
    assert records == before


def test_simulate_can_select_partial_request(fake_repo):
    status, response = invoke({"solver_mode": "GREEDY", "request_ids": ["REQ-0002"]})

    assert status == 200
    assert [score["request_id"] for score in response["data"]["request_scores"]] == ["REQ-0002"]


@pytest.mark.parametrize("request_id", ["REQ-0003", "REQ-9999"])
def test_simulate_rejects_ineligible_selection(fake_repo, request_id):
    status, response = invoke({"solver_mode": "GREEDY", "request_ids": [request_id]})

    assert status == 409
    assert response["error"]["code"] == "INVALID_STATE"


def test_simulate_with_no_eligible_requests(fake_repo, records):
    records[0][:] = records[0][2:]

    status, response = invoke({"solver_mode": "GREEDY"})

    assert status == 200
    assert response["data"]["allocations"] == []
    assert response["data"]["request_scores"] == []


@pytest.mark.parametrize("body", [
    "{", {}, {"solver_mode": "OTHER"}, {"solver_mode": "GREEDY", "request_ids": ["INV-0001"]},
    {"solver_mode": "GREEDY", "extra": True},
])
def test_simulate_rejects_invalid_body(fake_repo, body):
    status, response = invoke(body)

    assert status == 400
    assert response["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("user_id, expected", [
    (None, (401, "UNAUTHENTICATED")),
    ("USR-1001", (403, "FORBIDDEN")),
])
def test_simulate_requires_ngo_access(fake_repo, monkeypatch, user_id, expected):
    def unexpected_read(*args):
        pytest.fail("Unauthorized call read repository data")

    monkeypatch.setattr(endpoint.repo, "list_requests_by_status", unexpected_read)
    status, response = invoke({"solver_mode": "GREEDY"}, user_id)

    assert (status, response["error"]["code"]) == expected


def test_simulate_preserves_engine_validation_details(fake_repo, records):
    records[0][0]["approved_at"] = "invalid timestamp"

    status, response = invoke({"solver_mode": "GREEDY"})

    assert status == 400
    assert response["error"]["code"] == "VALIDATION_ERROR"
    assert response["error"]["details"][0]["field"] == "requests[0].approved_at"
