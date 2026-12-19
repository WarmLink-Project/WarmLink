import pytest

from allocation.scoring import haversine_km, score_requests


@pytest.fixture
def payload():
    return {
        "solver_mode": "GREEDY",
        "now": "2026-12-18T12:00:00Z",
        "requests": [{
            "request_id": "REQ-0001",
            "severity": "HIGH",
            "vulnerable_groups": ["CHILDREN", "CHILDREN", "ELDERLY"],
            "beneficiaries": 10,
            "approved_at": "2026-12-17T00:00:00Z",
            "location": {"lat": 0, "lng": 0},
            "items": [{"resource_type": "BLANKETS", "quantity_remaining": 1}],
        }],
        "inventory": [],
    }


def stock(resource_type, quantity, longitude, inventory_id):
    return {
        "resource_type": resource_type,
        "quantity_available": quantity,
        "location": {"lat": 0, "lng": longitude},
        "inventory_id": inventory_id,
        "depot_id": f"DEP-{inventory_id[-4:]}",
    }


@pytest.mark.parametrize("longitude, expected", [(0, 0), (1, 111.1949266), (180, 20015.086796)])
def test_haversine_equatorial_arc(longitude, expected):
    assert haversine_km({"lat": 0, "lng": 0}, {"lat": 0, "lng": longitude}) == pytest.approx(expected)


def test_weighted_priority_uses_nearest_relevant_stock(payload):
    payload["requests"][0]["items"].append({"resource_type": "FOOD", "quantity_remaining": 1})
    payload["inventory"] = [
        stock("BLANKETS", 0, 0, "INV-0001"),
        stock("WINTER_CLOTHES", 10, 0, "INV-0002"),
        stock("FOOD", 10, 1, "INV-0003"),
        stock("BLANKETS", 10, 0.1, "INV-0004"),
    ]
    # A 0.1-degree equatorial arc is 11.11949 km. L is 77.76101.
    # P = 22.5 + 13.75 + 4 + 7.5 + 7.776101 = 55.526101.
    assert score_requests(payload) == [{
        "request_id": "REQ-0001",
        "priority_score": 55.53,
        "components": pytest.approx({"S": 75, "V": 55, "N": 20, "W": 50, "L": 77.7610147}),
        "rank": 1,
    }]


def test_custom_caps_and_long_wait(payload):
    payload["config"] = {"beneficiary_cap": 8.0, "max_distance_km": 100}
    payload["requests"][0].update(
        severity="CRITICAL",
        approved_at="2026-12-14T12:00:00Z",
        vulnerable_groups=["CHILDREN", "PREGNANT", "ELDERLY", "DISABLED", "HOMELESS"],
    )
    payload["inventory"] = [stock("BLANKETS", 1, 1, "INV-0001")]

    row, = score_requests(payload)

    assert row["components"] == {"S": 100, "V": 100, "N": 100, "W": 100, "L": 0}
    assert row["priority_score"] == 90


def test_future_approval_and_no_stock(payload):
    payload["requests"][0]["approved_at"] = "2026-12-19T12:00:00Z"
    payload["config"] = {"beneficiary_cap": 20}

    row, = score_requests(payload)

    assert row["components"] == {"S": 75, "V": 55, "N": 50, "W": 0, "L": 0}
    assert row["priority_score"] == 46.25


def test_ranking_breaks_rounded_ties_by_approval_then_id(payload):
    request = payload["requests"][0]
    payload["requests"] = [
        dict(request, request_id="REQ-0001", approved_at="2026-12-17T00:00:01Z"),
        dict(request, request_id="REQ-0003", approved_at="2026-12-17T01:00:00+01:00"),
        dict(request, request_id="REQ-0002", approved_at="2026-12-17T00:00:00Z"),
        dict(request, request_id="REQ-0004", severity="CRITICAL"),
    ]

    rows = score_requests(payload)

    assert [(row["request_id"], row["priority_score"], row["rank"]) for row in rows] == [
        ("REQ-0004", 55.25, 1),
        ("REQ-0002", 47.75, 2),
        ("REQ-0003", 47.75, 3),
        ("REQ-0001", 47.75, 4),
    ]
    payload["requests"].reverse()
    assert score_requests(payload) == rows
