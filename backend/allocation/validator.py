"""Validate commit lines and check conservation in solver results."""

from collections import Counter

from common.errors import ValidationFailed
from common.validation import validate


def _demand_by_item(requests: list[dict]) -> dict:
    return {
        (request["request_id"], item["resource_type"]): int(item["quantity_remaining"])
        for request in requests
        for item in request["items"]
    }


def validate_lines(lines: list[dict], requests: list[dict], inventory: list[dict]) -> list[str]:
    """Check commit lines against the supplied request demand and inventory."""
    demand = _demand_by_item(requests)
    request_ids = {request["request_id"] for request in requests}
    stock_by_id = {stock["inventory_id"]: stock for stock in inventory}
    by_item = Counter()
    by_stock = Counter()
    errors = []

    for index, line in enumerate(lines):
        field = f"lines[{index}]"
        if not isinstance(line, dict):
            errors.append(f"{field} must be an object")
            continue

        quantity = line.get("quantity")
        integer_quantity = type(quantity) is int or (
            isinstance(quantity, float) and quantity.is_integer()
        )
        if not integer_quantity or quantity < 1:
            errors.append(f"{field}.quantity must be a positive integer")
            continue

        request_id = line.get("request_id")
        inventory_id = line.get("inventory_id")
        resource = line.get("resource_type")
        item = (request_id, resource)
        if not isinstance(request_id, str) or request_id not in request_ids:
            errors.append(f"{field}.request_id is unknown")
        elif not isinstance(resource, str) or item not in demand:
            errors.append(f"{field}.resource_type is not requested by {request_id}")
        else:
            by_item[item] += int(quantity)

        stock = stock_by_id.get(inventory_id) if isinstance(inventory_id, str) else None
        if stock is None:
            errors.append(f"{field}.inventory_id is unknown")
        else:
            by_stock[inventory_id] += int(quantity)
            if resource != stock["resource_type"]:
                errors.append(f"{field}.resource_type does not match inventory {inventory_id}")
            if "depot_id" in line and line["depot_id"] != stock.get("depot_id"):
                errors.append(f"{field}.depot_id does not match inventory {inventory_id}")

    for inventory_id, quantity in by_stock.items():
        if quantity > stock_by_id[inventory_id]["quantity_available"]:
            errors.append(f"{inventory_id}: allocated quantity exceeds available stock")
    for (request_id, resource), quantity in by_item.items():
        if quantity > demand[request_id, resource]:
            errors.append(f"{request_id} {resource}: allocated quantity exceeds remaining demand")
    return errors


def validate_result(result: dict, requests: list[dict], inventory: list[dict]) -> list[str]:
    """Check output shape, allocation lines, and stock and demand conservation."""
    try:
        validate(result, "allocation.output.schema.json")
    except ValidationFailed as exc:
        return [f"{detail['field']}: {detail['issue']}" for detail in exc.details]

    lines = result["allocations"]
    errors = validate_lines(lines, requests, inventory)
    if errors:
        return errors

    allocated_by_stock = Counter()
    allocated_by_item = Counter()
    for line in lines:
        quantity = int(line["quantity"])
        allocated_by_stock[line["inventory_id"]] += quantity
        allocated_by_item[line["request_id"], line["resource_type"]] += quantity

    expected_remaining = {
        stock["inventory_id"]: int(stock["quantity_available"]) - allocated_by_stock[stock["inventory_id"]]
        for stock in inventory
    }
    remaining = {}
    for row in result["remaining_inventory"]:
        inventory_id = row["inventory_id"]
        if inventory_id in remaining:
            errors.append(f"{inventory_id}: duplicate remaining inventory row")
        remaining[inventory_id] = row["quantity_available"]
    for inventory_id in remaining:
        if inventory_id not in expected_remaining:
            errors.append(f"{inventory_id}: unknown remaining inventory ID")
    for inventory_id, expected in expected_remaining.items():
        if remaining.get(inventory_id) != expected:
            errors.append(f"{inventory_id}: remaining inventory must equal {expected}")

    demand = _demand_by_item(requests)
    unmet = Counter()
    for row in result["unmet"]:
        item = (row["request_id"], row["resource_type"])
        if item not in demand:
            errors.append(f"{item[0]} {item[1]}: unmet row has no matching request item")
        unmet[item] += int(row["quantity"])
    for (request_id, resource), needed in demand.items():
        item = (request_id, resource)
        if unmet[item] + allocated_by_item[item] != needed:
            errors.append(f"{request_id} {resource}: allocated plus unmet must equal {needed}")
    return errors
