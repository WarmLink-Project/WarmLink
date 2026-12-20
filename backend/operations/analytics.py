"""Pure analytics calculations (architecture D9, section 7.10). Owner: Maps-Ops.

Inputs are plain lists of entities as returned by Backend's repo; nothing here touches AWS.
Conventions (section 7.10 leaves these open, so they are fixed here and documented in the README):
  * requests.total, by_status and by_severity count ALL requests, including rejected ones.
  * beneficiaries_total and the requested/allocated/delivered totals use NON-REJECTED requests,
    the same population as fulfillment_rate.
  * by_status maps list only the statuses that occur (as in the section 7.10 example).
"""
from __future__ import annotations

from collections import Counter
from typing import Iterable

from common.enums import REQUEST_STATUS, RESOURCE_TYPE

RESOURCE_TYPES = (RESOURCE_TYPE.BLANKETS, RESOURCE_TYPE.WINTER_CLOTHES, RESOURCE_TYPE.FOOD)
RATE_DECIMALS = 4


def _counts(values: Iterable[str]) -> dict:
    return dict(sorted(Counter(v for v in values if v is not None).items()))


def non_rejected(requests: Iterable[dict]) -> list[dict]:
    return [r for r in requests if r.get("status") != REQUEST_STATUS.REJECTED]


def _sum_request_items(requests: Iterable[dict], field: str, resource_type: str | None = None) -> int:
    return sum(
        int(item.get(field, 0))
        for r in requests
        for item in r.get("items", [])
        if resource_type is None or item.get("resource_type") == resource_type
    )


def inventory_totals(inventory: Iterable[dict]) -> dict:
    totals: dict[str, int] = {}
    for record in inventory:
        rt = record.get("resource_type")
        totals[rt] = totals.get(rt, 0) + int(record.get("quantity_available", 0))
    return dict(sorted(totals.items()))


def fulfillment_rate(requests: Iterable[dict]) -> float:
    """Total quantity_delivered / total quantity_requested over non-rejected requests; 0.0 if nothing requested."""
    active = non_rejected(requests)
    requested = _sum_request_items(active, "quantity_requested")
    if requested == 0:
        return 0.0
    return round(_sum_request_items(active, "quantity_delivered") / requested, RATE_DECIMALS)


def summarize(requests: list[dict], deliveries: list[dict], inventory: list[dict]) -> dict:
    """Response data for GET /analytics/summary."""
    active = non_rejected(requests)
    return {
        "requests": {
            "total": len(requests),
            "by_status": _counts(r.get("status") for r in requests),
            "by_severity": _counts(r.get("severity") for r in requests),
        },
        "beneficiaries_total": sum(int(r.get("beneficiaries", 0)) for r in active),
        "deliveries": {
            "total": len(deliveries),
            "by_status": _counts(d.get("status") for d in deliveries),
        },
        "fulfillment_rate": fulfillment_rate(requests),
        "inventory_totals": inventory_totals(inventory),
    }


def resource_breakdown(requests: list[dict], inventory: list[dict], donations: list[dict]) -> dict:
    """Response data for GET /analytics/resources: one row per RESOURCE_TYPE, always all three."""
    active = non_rejected(requests)
    available = inventory_totals(inventory)
    rows = []
    for rt in RESOURCE_TYPES:
        donated = sum(
            int(item.get("quantity", 0))
            for donation in donations
            for item in donation.get("items", [])
            if item.get("resource_type") == rt
        )
        rows.append({
            "resource_type": rt,
            "requested": _sum_request_items(active, "quantity_requested", rt),
            "allocated": _sum_request_items(active, "quantity_allocated", rt),
            "delivered": _sum_request_items(active, "quantity_delivered", rt),
            "available": available.get(rt, 0),
            "donated": donated,
        })
    return {"resources": rows}
