import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from allocation.engine import run_allocation
from allocation.validator import validate_result


@pytest.fixture
def payload():
    sample = Path(__file__).resolve().parents[1] / "sample" / "input.json"
    return json.loads(sample.read_text())


@pytest.mark.parametrize("mode", ["MILP", "HYBRID"])
def test_real_solver_improves_demo_and_reuses_baseline_scores(payload, mode):
    pytest.importorskip("scipy.optimize")
    baseline = run_allocation(payload)
    payload["solver_mode"] = mode

    result = run_allocation(payload)

    assert result["solver_used"] == "MILP"
    assert result["fallback_used"] is False
    assert result["objective_value"] > baseline["objective_value"]
    assert result["request_scores"] == baseline["request_scores"]
    assert validate_result(result, payload["requests"], payload["inventory"]) == []


def test_missing_scipy_returns_greedy(payload, monkeypatch):
    baseline = run_allocation(payload)
    payload["solver_mode"] = "MILP"

    def unavailable():
        raise ImportError("SciPy unavailable")

    monkeypatch.setattr("allocation.milp._load_scipy", unavailable)

    assert run_allocation(payload) == dict(
        baseline, fallback_used=True, fallback_reason="MILP_IMPORT_ERROR"
    )


@pytest.mark.parametrize("status, solution, reason", [
    (1, None, "MILP_TIMEOUT"),
    (2, None, "MILP_INFEASIBLE"),
    (0, 1, "MILP_VALIDATION_FAILED"),
    (0, [[1]], "MILP_VALIDATION_FAILED"),
    (0, [0.5], "MILP_VALIDATION_FAILED"),
    (0, [float("nan")], "MILP_VALIDATION_FAILED"),
    (0, [41], "MILP_VALIDATION_FAILED"),
    (0, [0], "MILP_VALIDATION_FAILED"),
])
def test_solver_failures_keep_greedy_result(payload, monkeypatch, status, solution, reason):
    payload["requests"] = payload["requests"][:1]
    payload["inventory"] = payload["inventory"][:1]
    baseline = run_allocation(payload)
    payload.update(solver_mode="HYBRID", config={"milp_time_limit_seconds": 0.25})

    def fake_solver(**kwargs):
        assert kwargs["options"]["time_limit"] == 0.25
        assert kwargs["integrality"] == 1
        return SimpleNamespace(status=status, success=status == 0, x=solution)

    def fake_matrix(*args, **kwargs):
        return SimpleNamespace(tocsc=lambda: None)

    monkeypatch.setattr(
        "allocation.milp._load_scipy",
        lambda: (lambda *args: None, fake_solver, fake_matrix),
    )

    assert run_allocation(payload) == dict(baseline, fallback_used=True, fallback_reason=reason)


def test_greedy_does_not_attempt_to_import_scipy(payload, monkeypatch):
    def unexpected_import():
        pytest.fail("Greedy attempted to import SciPy")

    monkeypatch.setattr("allocation.milp._load_scipy", unexpected_import)

    assert run_allocation(payload)["solver_used"] == "GREEDY"


def test_tiny_objective_difference_is_accepted(payload, monkeypatch):
    baseline = run_allocation(payload)
    payload["solver_mode"] = "MILP"

    def optimized(_, greedy):
        return dict(greedy, solver_used="MILP", objective_value=greedy["objective_value"] - 1e-8)

    monkeypatch.setattr("allocation.engine.run_milp", optimized)

    assert run_allocation(payload)["solver_used"] == "MILP"


def test_milp_reserves_nearest_depot_for_request_with_farther_alternative():
    pytest.importorskip("scipy.optimize")

    def request(request_id, severity, longitude):
        return {
            "request_id": request_id,
            "approved_at": "2026-12-18T00:00:00Z",
            "severity": severity,
            "beneficiaries": 1,
            "vulnerable_groups": [],
            "location": {"lat": 0, "lng": longitude},
            "items": [{"resource_type": "BLANKETS", "quantity_remaining": 1}],
        }

    def stock(index, longitude):
        return {
            "inventory_id": f"INV-{index:04d}",
            "depot_id": f"DEP-{index:04d}",
            "resource_type": "BLANKETS",
            "location": {"lat": 0, "lng": longitude},
            "quantity_available": 1,
        }

    payload = {
        "now": "2026-12-18T12:00:00Z",
        "solver_mode": "GREEDY",
        "requests": [request("REQ-0001", "HIGH", 0.1), request("REQ-0002", "LOW", 0)],
        "inventory": [stock(1, 0), stock(2, 0.3)],
    }
    greedy = run_allocation(payload)
    milp = run_allocation(dict(payload, solver_mode="MILP"))

    assert milp["solver_used"] == "MILP"
    assert not milp["fallback_used"]
    assert greedy["unmet"] == milp["unmet"] == []
    assert [(line["request_id"], line["inventory_id"]) for line in greedy["allocations"]] == [
        ("REQ-0001", "INV-0001"), ("REQ-0002", "INV-0002"),
    ]
    assert [(line["request_id"], line["inventory_id"]) for line in milp["allocations"]] == [
        ("REQ-0001", "INV-0002"), ("REQ-0002", "INV-0001"),
    ]
    # The two plans allocate the same quantities to each request. The gain is
    # the distance penalty saved over 0.2 degrees of equatorial arc.
    assert milp["objective_value"] - greedy["objective_value"] == pytest.approx(0.02 * 22.2389853)
