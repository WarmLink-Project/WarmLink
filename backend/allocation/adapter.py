"""Project stored requests and inventory into the allocation input contract."""

from common.enums import SolverMode


def _coordinates(location: dict) -> dict:
    return {"lat": location["lat"], "lng": location["lng"]}


def build_engine_input(requests: list[dict], inventory: list[dict]) -> dict:
    """Build a Greedy payload from eligible requests and a stock snapshot."""
    engine_requests = []
    for request in requests:
        items = []
        for item in request["items"]:
            if "quantity_requested" in item:
                remaining = item["quantity_requested"] - item["quantity_allocated"]
            else:
                remaining = item["quantity_remaining"]
            if remaining > 0:
                items.append({
                    "resource_type": item["resource_type"],
                    "quantity_remaining": remaining,
                })
        if items:
            engine_requests.append({
                "request_id": request["request_id"],
                "approved_at": request["approved_at"],
                "severity": request["severity"],
                "beneficiaries": request["beneficiaries"],
                "vulnerable_groups": list(request["vulnerable_groups"]),
                "location": _coordinates(request["location"]),
                "items": items,
            })

    return {
        "solver_mode": SolverMode.GREEDY.value,
        "requests": engine_requests,
        "inventory": [
            {
                "inventory_id": stock["inventory_id"],
                "depot_id": stock["depot_id"],
                "resource_type": stock["resource_type"],
                "location": _coordinates(stock["location"]),
                "quantity_available": stock["quantity_available"],
            }
            for stock in inventory
        ],
    }
