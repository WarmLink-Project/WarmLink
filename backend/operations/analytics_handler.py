"""Analytics endpoints (architecture section 7.10). Owner: Maps-Ops.

GET /api/v1/analytics/summary    NGO, DONOR
GET /api/v1/analytics/resources  NGO, DONOR
"""
from __future__ import annotations

from common.enums import ROLE
from operations import analytics
from operations.deps import Deps
from operations.http_utils import endpoint, require_role

ALLOWED = (ROLE.NGO, ROLE.DONOR)


@endpoint
def get_summary(event: dict, caller: dict, deps: Deps):
    require_role(caller, *ALLOWED)
    data = analytics.summarize(
        requests=deps.list_requests(),
        deliveries=deps.list_deliveries(limit=1000),
        inventory=deps.list_inventory(),
    )
    return deps.ok(data)


@endpoint
def get_resources(event: dict, caller: dict, deps: Deps):
    require_role(caller, *ALLOWED)
    data = analytics.resource_breakdown(
        requests=deps.list_requests(),
        inventory=deps.list_inventory(),
        donations=deps.list_donations(),
    )
    return deps.ok(data)
