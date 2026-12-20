"""Optional SciPy optimization over matching request items and inventory."""

from math import isclose, isfinite
from numbers import Real

from allocation.scoring import allocation_coefficient, haversine_km


class MilpFailure(Exception):
    """A solver failure carrying a contract-defined fallback reason."""


def _load_scipy():
    from scipy.optimize import LinearConstraint, milp
    from scipy.sparse import coo_matrix

    return LinearConstraint, milp, coo_matrix


def run_milp(payload: dict, baseline: dict) -> dict:
    """Optimize a validated payload using the Greedy baseline's score rows."""
    scores = baseline["request_scores"]
    requests = {request["request_id"]: request for request in payload["requests"]}
    inventory = payload["inventory"]
    stock = [int(row["quantity_available"]) for row in inventory]
    demand = []
    items = []
    edges = []
    coefficients = []
    constraint_rows = []
    constraint_columns = []

    for score in scores:
        request = requests[score["request_id"]]
        for item in request["items"]:
            resource = item["resource_type"]
            item_index = len(items)
            items.append((score, resource))
            demand.append(int(item["quantity_remaining"]))
            for stock_index, depot_stock in enumerate(inventory):
                if not stock[stock_index] or depot_stock["resource_type"] != resource:
                    continue
                distance = haversine_km(request["location"], depot_stock["location"])
                constraint_rows.extend((stock_index, len(stock) + item_index))
                constraint_columns.extend((len(edges), len(edges)))
                edges.append((stock_index, item_index))
                coefficients.append(allocation_coefficient(score["priority_score"], distance))

    if not edges:
        return baseline

    try:
        linear_constraint, solve, sparse_matrix = _load_scipy()
    except Exception as exc:
        raise MilpFailure("MILP_IMPORT_ERROR") from exc

    limits = stock + demand
    try:
        matrix = sparse_matrix(
            ([1.0] * len(constraint_rows), (constraint_rows, constraint_columns)),
            shape=(len(limits), len(edges)),
        ).tocsc()
        solved = solve(
            c=[-coefficient for coefficient in coefficients],
            integrality=1,
            constraints=linear_constraint(matrix, 0, limits),
            options={"time_limit": payload.get("config", {}).get("milp_time_limit_seconds", 5)},
        )
    except Exception as exc:
        raise MilpFailure("MILP_INFEASIBLE") from exc

    if solved.status == 1:
        raise MilpFailure("MILP_TIMEOUT")
    if solved.status != 0 or not solved.success:
        raise MilpFailure("MILP_INFEASIBLE")

    try:
        values = list(solved.x)
    except (AttributeError, TypeError) as exc:
        raise MilpFailure("MILP_VALIDATION_FAILED") from exc
    if len(values) != len(edges):
        raise MilpFailure("MILP_VALIDATION_FAILED")

    allocations = []
    objective = 0
    for (stock_index, item_index), coefficient, value in zip(edges, coefficients, values):
        if not isinstance(value, Real) or not isfinite(value):
            raise MilpFailure("MILP_VALIDATION_FAILED")
        quantity = round(value)
        if quantity < 0 or not isclose(value, quantity, rel_tol=0, abs_tol=1e-6):
            raise MilpFailure("MILP_VALIDATION_FAILED")
        if quantity == 0:
            continue
        score, resource = items[item_index]
        depot_stock = inventory[stock_index]
        stock[stock_index] -= quantity
        demand[item_index] -= quantity
        objective += coefficient * quantity
        allocations.append({
            "request_id": score["request_id"],
            "resource_type": resource,
            "inventory_id": depot_stock["inventory_id"],
            "depot_id": depot_stock["depot_id"],
            "quantity": quantity,
            "priority_score": score["priority_score"],
            "rank": score["rank"],
        })

    return {
        "solver_used": "MILP",
        "fallback_used": False,
        "fallback_reason": None,
        "objective_value": objective,
        "allocations": allocations,
        "request_scores": scores,
        "unmet": [
            {"request_id": score["request_id"], "resource_type": resource, "quantity": quantity}
            for (score, resource), quantity in zip(items, demand)
            if quantity > 0
        ],
        "remaining_inventory": [
            {"inventory_id": row["inventory_id"], "quantity_available": quantity}
            for row, quantity in zip(inventory, stock)
        ],
    }
