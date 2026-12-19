"""Compute and rank request scores for validated allocation input."""

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0
SEVERITY_SCORES = {"LOW": 25, "MEDIUM": 50, "HIGH": 75, "CRITICAL": 100}
VULNERABILITY_WEIGHTS = {
    "CHILDREN": 30,
    "PREGNANT": 30,
    "ELDERLY": 25,
    "DISABLED": 25,
    "HOMELESS": 25,
}


def haversine_km(origin: dict, destination: dict) -> float:
    """Return the great-circle distance between two lat/lng locations."""
    start_lat = radians(origin["lat"])
    end_lat = radians(destination["lat"])
    delta_lat = end_lat - start_lat
    delta_lng = radians(destination["lng"] - origin["lng"])
    haversine = sin(delta_lat / 2) ** 2 + cos(start_lat) * cos(end_lat) * sin(delta_lng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, haversine)))


def allocation_coefficient(priority: float, distance_km: float) -> float:
    return max(priority - 0.02 * distance_km, 0.01)


def score_requests(payload: dict) -> list[dict]:
    """Return ranked score rows for a validated payload in the engine input shape."""
    config = payload.get("config", {})
    beneficiary_cap = int(config.get("beneficiary_cap", 50))
    max_distance_km = config.get("max_distance_km", 50)
    now = datetime.fromisoformat(payload["now"]) if "now" in payload else datetime.now(timezone.utc)

    stocked_locations = {}
    for stock in payload["inventory"]:
        if stock["quantity_available"] > 0:
            stocked_locations.setdefault(stock["resource_type"], []).append(stock["location"])

    scored = []
    for request in payload["requests"]:
        approved_at = datetime.fromisoformat(request["approved_at"])
        hours_waiting = (now - approved_at).total_seconds() / 3600
        nearest_distance = min(
            (
                haversine_km(request["location"], location)
                for item in request["items"]
                for location in stocked_locations.get(item["resource_type"], ())
            ),
            default=max_distance_km,
        )

        severity = SEVERITY_SCORES[request["severity"]]
        vulnerability = min(100, sum(
            VULNERABILITY_WEIGHTS[group] for group in set(request["vulnerable_groups"])
        ))
        beneficiaries = 100 * (min(request["beneficiaries"], beneficiary_cap) / beneficiary_cap)
        waiting = 100 * (min(72, max(0, hours_waiting)) / 72)
        logistics = 100 * (1 - min(nearest_distance, max_distance_km) / max_distance_km)
        priority = round(
            (30 * severity + 25 * vulnerability + 20 * beneficiaries
             + 15 * waiting + 10 * logistics) / 100,
            2,
        )
        scored.append((approved_at, {
            "request_id": request["request_id"],
            "priority_score": priority,
            "components": {
                "S": severity,
                "V": vulnerability,
                "N": beneficiaries,
                "W": waiting,
                "L": logistics,
            },
        }))

    scored.sort(key=lambda entry: (-entry[1]["priority_score"], entry[0], entry[1]["request_id"]))
    return [dict(row, rank=rank) for rank, (_, row) in enumerate(scored, start=1)]
