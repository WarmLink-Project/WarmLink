"""Allocate available stock in request priority and depot distance order."""

from allocation.scoring import allocation_coefficient, haversine_km, score_requests


def run_greedy(payload: dict) -> dict:
    """Return Greedy results for a validated allocation payload."""
    scores = score_requests(payload)
    requests = {request["request_id"]: request for request in payload["requests"]}
    stock_by_resource = {}
    remaining = {}
    for stock in payload["inventory"]:
        inventory_id = stock["inventory_id"]
        remaining[inventory_id] = int(stock["quantity_available"])
        stock_by_resource.setdefault(stock["resource_type"], []).append(stock)

    allocations = []
    unmet = []
    objective_value = 0
    for score in scores:
        request_id = score["request_id"]
        priority = score["priority_score"]
        request = requests[request_id]
        for item in request["items"]:
            resource = item["resource_type"]
            need = int(item["quantity_remaining"])
            candidates = sorted(
                (haversine_km(request["location"], stock["location"]), stock["inventory_id"], stock)
                for stock in stock_by_resource.get(resource, ())
                if remaining[stock["inventory_id"]] > 0
            )
            for distance, inventory_id, stock in candidates:
                quantity = min(need, remaining[inventory_id])
                remaining[inventory_id] -= quantity
                need -= quantity
                objective_value += quantity * allocation_coefficient(priority, distance)
                allocations.append({
                    "request_id": request_id,
                    "resource_type": resource,
                    "inventory_id": inventory_id,
                    "depot_id": stock["depot_id"],
                    "quantity": quantity,
                    "priority_score": priority,
                    "rank": score["rank"],
                })
                if need == 0:
                    break
            if need:
                unmet.append({"request_id": request_id, "resource_type": resource, "quantity": need})

    return {
        "solver_used": "GREEDY",
        "fallback_used": False,
        "fallback_reason": None,
        "objective_value": objective_value,
        "allocations": allocations,
        "request_scores": scores,
        "unmet": unmet,
        "remaining_inventory": [
            {"inventory_id": inventory_id, "quantity_available": quantity}
            for inventory_id, quantity in remaining.items()
        ],
    }
