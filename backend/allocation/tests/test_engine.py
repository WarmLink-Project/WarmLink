from copy import deepcopy

import pytest

from allocation.engine import AllocationInputError, run_allocation
from allocation.validator import validate_lines
from common.validation import validate


@pytest.fixture
def payload():
    return {
        "solver_mode": "HYBRID",
        "now": "2026-12-18T10:00:00Z",
        "requests": [{
            "request_id": "REQ-0001",
            "approved_at": "2026-12-18T09:30:00Z",
            "severity": "HIGH",
            "beneficiaries": 5,
            "vulnerable_groups": ["CHILDREN"],
            "location": {"lat": 28.65, "lng": 77.24},
            "items": [{"resource_type": "BLANKETS", "quantity_remaining": 5.0}],
        }],
        "inventory": [{
            "inventory_id": "INV-0001",
            "depot_id": "DEP-0001",
            "resource_type": "BLANKETS",
            "location": {"lat": 28.63, "lng": 77.22},
            "quantity_available": 3.0,
        }],
    }


@pytest.mark.parametrize("mode", ["GREEDY", "MILP", "HYBRID"])
def test_valid_payload_returns_greedy_shortage(payload, mode):
    payload["solver_mode"] = mode
    original = deepcopy(payload)

    result = run_allocation(payload)

    validate(result, "allocation.output.schema.json")
    assert result["solver_used"] == "GREEDY"
    assert result["fallback_used"] is False
    assert result["fallback_reason"] is None
    line, = result["allocations"]
    assert line["quantity"] == 3
    assert isinstance(line["quantity"], int)
    assert result["unmet"] == [
        {"request_id": "REQ-0001", "resource_type": "BLANKETS", "quantity": 2}
    ]
    assert result["remaining_inventory"] == [{"inventory_id": "INV-0001", "quantity_available": 0}]
    assert payload == original


def test_higher_priority_request_gets_stock_first(payload):
    request = payload["requests"][0]
    higher_priority = deepcopy(request)
    higher_priority.update(request_id="REQ-0002", severity="CRITICAL")
    payload["requests"].append(higher_priority)

    result = run_allocation(payload)

    line, = result["allocations"]
    assert (line["request_id"], line["rank"], line["quantity"]) == ("REQ-0002", 1, 3)
    assert [(row["request_id"], row["quantity"]) for row in result["unmet"]] == [
        ("REQ-0002", 2), ("REQ-0001", 5)
    ]


def test_nearest_depots_and_inventory_id_ties(payload):
    payload["requests"][0]["location"] = {"lat": 0, "lng": 0}
    stock = payload["inventory"][0]
    payload["inventory"] = [
        dict(stock, inventory_id="INV-0002", depot_id="DEP-0002",
             location={"lat": 0, "lng": -0.1}, quantity_available=1),
        dict(stock, location={"lat": 0, "lng": 0.1}, quantity_available=1),
        dict(stock, inventory_id="INV-0003", depot_id="DEP-0003",
             location={"lat": 0, "lng": 1}, quantity_available=4),
    ]

    result = run_allocation(payload)

    assert [(line["inventory_id"], line["quantity"]) for line in result["allocations"]] == [
        ("INV-0001", 1), ("INV-0002", 1), ("INV-0003", 3)
    ]
    assert result["unmet"] == []
    assert result["remaining_inventory"][-1]["quantity_available"] == 1
    # P is 39.88. Equatorial arcs of 0.1 and 1 degree are 11.11949 and 111.19493 km.
    assert result["request_scores"][0]["priority_score"] == 39.88
    assert result["objective_value"] == pytest.approx(39.88 * 5 - 0.02 * (2 * 11.11949 + 3 * 111.19493))


def test_multiple_resource_types(payload):
    payload["requests"][0]["items"].append({"resource_type": "FOOD", "quantity_remaining": 1})
    payload["inventory"].append(dict(
        payload["inventory"][0], inventory_id="INV-0002", resource_type="FOOD",
        quantity_available=2,
    ))

    result = run_allocation(payload)

    assert [(line["resource_type"], line["quantity"]) for line in result["allocations"]] == [
        ("BLANKETS", 3), ("FOOD", 1)
    ]
    assert [(row["resource_type"], row["quantity"]) for row in result["unmet"]] == [("BLANKETS", 2)]
    assert result["remaining_inventory"][-1]["quantity_available"] == 1


def test_empty_inventory_leaves_all_demand_unmet(payload):
    payload["inventory"] = []

    result = run_allocation(payload)

    assert result["allocations"] == result["remaining_inventory"] == []
    assert result["objective_value"] == 0
    assert result["unmet"] == [
        {"request_id": "REQ-0001", "resource_type": "BLANKETS", "quantity": 5}
    ]


def test_empty_payload_with_required_fields_only():
    result = run_allocation({"solver_mode": "GREEDY", "requests": [], "inventory": []})

    validate(result, "allocation.output.schema.json")
    assert result["unmet"] == result["remaining_inventory"] == []


@pytest.mark.parametrize("payload, field", [
    ({}, "body"),
    ([], "body"),
    ({"solver_mode": "UNKNOWN", "requests": [], "inventory": []}, "solver_mode"),
])
def test_schema_errors_keep_shared_field_details(payload, field):
    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == field


def test_rejects_zero_remaining_quantity(payload):
    payload["requests"][0]["items"][0]["quantity_remaining"] = 0

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == "requests[0].items[0].quantity_remaining"


def test_rejects_invalid_now(payload):
    payload["now"] = "tomorrow"

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == "now"


def test_rejects_approval_without_timezone(payload):
    payload["requests"][0]["approved_at"] = "2026-12-18T09:30:00"

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == "requests[0].approved_at"


@pytest.mark.parametrize("collection, key", [
    ("requests", "request_id"),
    ("inventory", "inventory_id"),
])
def test_rejects_duplicate_ids(payload, collection, key):
    payload[collection].append(deepcopy(payload[collection][0]))

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == f"{collection}[1].{key}"


def test_rejects_duplicate_resources_within_request(payload):
    items = payload["requests"][0]["items"]
    items.append(deepcopy(items[0]))

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == "requests[0].items[1].resource_type"


def test_accepts_same_resource_in_different_requests(payload):
    second = deepcopy(payload["requests"][0])
    second["request_id"] = "REQ-0002"
    payload["requests"].append(second)

    assert len(run_allocation(payload)["unmet"]) == 2


@pytest.mark.parametrize("key", [
    "milp_time_limit_seconds",
    "max_distance_km",
    "beneficiary_cap",
])
@pytest.mark.parametrize("value", [0, -1, float("inf"), float("-inf"), float("nan")])
def test_rejects_invalid_config_values(payload, key, value):
    payload["config"] = {key: value}

    with pytest.raises(AllocationInputError) as error:
        run_allocation(payload)

    assert error.value.args[0][0]["field"] == f"config.{key}"


def test_accepts_positive_finite_config_values(payload):
    payload["config"] = {
        "milp_time_limit_seconds": 0.5,
        "max_distance_km": 2.5,
        "beneficiary_cap": 10**400,
    }

    validate(run_allocation(payload), "allocation.output.schema.json")


@pytest.mark.parametrize("quantity", [None, True, 0, -1, 1.5, "1", float("inf")])
def test_commit_validator_rejects_invalid_quantities(payload, quantity):
    line = {
        "request_id": "REQ-0001", "inventory_id": "INV-0001",
        "resource_type": "BLANKETS", "quantity": quantity,
    }
    errors = validate_lines([line], payload["requests"], payload["inventory"])

    assert any("lines[0].quantity" in error for error in errors)


@pytest.mark.parametrize("field, value", [
    ("request_id", "REQ-9999"),
    ("inventory_id", "INV-9999"),
    ("resource_type", "FOOD"),
])
def test_commit_validator_rejects_unknown_ids_and_resource_mismatch(payload, field, value):
    line = {
        "request_id": "REQ-0001", "inventory_id": "INV-0001",
        "resource_type": "BLANKETS", "quantity": 1,
    }
    line[field] = value

    errors = validate_lines([line], payload["requests"], payload["inventory"])
    assert any(f"lines[0].{field}" in error for error in errors)


def test_commit_validator_checks_aggregate_allocation(payload):
    line = {
        "request_id": "REQ-0001", "inventory_id": "INV-0001",
        "resource_type": "BLANKETS", "quantity": 3,
    }
    assert validate_lines([line], payload["requests"], payload["inventory"]) == []

    errors = validate_lines([line, line], payload["requests"], payload["inventory"])
    assert any("exceeds available stock" in error for error in errors)
    assert any("exceeds remaining demand" in error for error in errors)


@pytest.mark.parametrize("section, invalid_rows, message", [
    ("remaining_inventory", [], "remaining inventory must equal 0"),
    ("remaining_inventory", [{"inventory_id": "INV-0001", "quantity_available": 1}],
     "remaining inventory must equal 0"),
    ("remaining_inventory", [{"inventory_id": "INV-0001", "quantity_available": -1}],
     "remaining_inventory"),
    ("remaining_inventory", [{"inventory_id": "INV-9999", "quantity_available": 0}],
     "unknown remaining inventory ID"),
    ("remaining_inventory", [{"inventory_id": "INV-0001", "quantity_available": 0}] * 2,
     "duplicate remaining inventory row"),
    ("unmet", [], "allocated plus unmet must equal 5"),
    ("unmet", [{"request_id": "REQ-0001", "resource_type": "BLANKETS", "quantity": 3}],
     "allocated plus unmet must equal 5"),
    ("unmet", [{"request_id": "REQ-0001", "resource_type": "FOOD", "quantity": 2}],
     "unmet row has no matching request item"),
])
def test_engine_rejects_invalid_solver_results(payload, monkeypatch, section, invalid_rows, message):
    result = run_allocation(payload)
    result[section] = invalid_rows
    monkeypatch.setattr("allocation.engine.run_greedy", lambda _: result)

    with pytest.raises(RuntimeError, match=message):
        run_allocation(payload)


def test_engine_rejects_solver_allocations_over_stock(payload, monkeypatch):
    result = run_allocation(payload)
    result["allocations"].append(result["allocations"][0].copy())
    monkeypatch.setattr("allocation.engine.run_greedy", lambda _: result)

    with pytest.raises(RuntimeError, match="exceeds available stock"):
        run_allocation(payload)
