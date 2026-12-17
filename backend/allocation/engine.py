"""Validate allocation input and run the Greedy solver."""

from datetime import datetime
from math import isfinite

from allocation.greedy import run_greedy
from allocation.validator import validate_result
from common.errors import ValidationFailed
from common.validation import validate


class AllocationInputError(Exception):
    """The payload failed allocation input validation."""


def _validate_timestamp(value: str, field: str) -> None:
    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError:
        timestamp = None
    if timestamp is None or timestamp.tzinfo is None:
        raise AllocationInputError([
            {"field": field, "issue": "must be an ISO-8601 timestamp with a timezone"}
        ])


def _reject_duplicates(rows: list, key: str, field: str) -> None:
    seen = set()
    for index, row in enumerate(rows):
        value = row[key]
        if value in seen:
            raise AllocationInputError([
                {"field": f"{field}[{index}].{key}", "issue": f"duplicate value: {value}"}
            ])
        seen.add(value)


def run_allocation(payload: dict) -> dict:
    """Validate the input and return Greedy allocation results."""
    try:
        validate(payload, "allocation.input.schema.json")
    except ValidationFailed as exc:
        raise AllocationInputError(exc.details) from None

    config = payload.get("config", {})
    for key in ("milp_time_limit_seconds", "max_distance_km", "beneficiary_cap"):
        if key in config:
            value = config[key]
            # Integers are always finite and may exceed the float range.
            if value <= 0 or (not isinstance(value, int) and not isfinite(value)):
                raise AllocationInputError([
                    {"field": f"config.{key}", "issue": "must be positive and finite"}
                ])

    _reject_duplicates(payload["requests"], "request_id", "requests")
    _reject_duplicates(payload["inventory"], "inventory_id", "inventory")

    if "now" in payload:
        _validate_timestamp(payload["now"], "now")
    for index, request in enumerate(payload["requests"]):
        _validate_timestamp(request["approved_at"], f"requests[{index}].approved_at")
        _reject_duplicates(request["items"], "resource_type", f"requests[{index}].items")

    result = run_greedy(payload)
    errors = validate_result(result, payload["requests"], payload["inventory"])
    if errors:
        raise RuntimeError("Invalid allocation result: " + "; ".join(errors))
    return result
