"""Map marker endpoint (architecture section 7.10). Owner: Maps-Ops.

GET /api/v1/map/markers   NGO, VOLUNTEER, REQUESTER, DONOR
Query: kind (REQUEST|DEPOT|DELIVERY), severity, status. Each is optional and single-valued.

Role filtering:
  NGO        all requests, depots and deliveries
  REQUESTER  own requests and depots
  VOLUNTEER  own deliveries and depots
  DONOR      depots only

Coordinates always come from stored data. An entity without valid coordinates is left out, never guessed.
Markers carry no personal data: no names, descriptions or contact details.
"""
from __future__ import annotations

from typing import Optional

from common.enums import DELIVERY_STATUS, REQUEST_STATUS, ROLE, SEVERITY
from operations.delivery_rules import VALIDATION_ERROR, RuleError
from operations.deps import Deps
from operations.http_utils import endpoint, require_role

KIND_REQUEST, KIND_DEPOT, KIND_DELIVERY = "REQUEST", "DEPOT", "DELIVERY"
KINDS = (KIND_REQUEST, KIND_DEPOT, KIND_DELIVERY)
_SEVERITIES = tuple(v for k, v in vars(SEVERITY).items() if not k.startswith("_"))
_STATUSES = tuple(v for cls in (REQUEST_STATUS, DELIVERY_STATUS) for k, v in vars(cls).items() if not k.startswith("_"))


def _valid_coord(lat, lng) -> bool:
    ok = lambda v, lim: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) <= lim  # noqa: E731
    return ok(lat, 90) and ok(lng, 180)


def validate_query(params: Optional[dict]) -> dict:
    params = params or {}
    problems = []
    for field, allowed in (("kind", KINDS), ("severity", _SEVERITIES), ("status", _STATUSES)):
        value = params.get(field)
        if value is not None and value not in allowed:
            problems.append({"field": field, "issue": "unknown value"})
    if problems:
        raise RuleError(VALIDATION_ERROR, "Invalid query parameters.", problems)
    return {k: params.get(k) for k in ("kind", "severity", "status")}


def _request_marker(r: dict) -> Optional[dict]:
    loc = r.get("location") or {}
    if not _valid_coord(loc.get("lat"), loc.get("lng")):
        return None
    return {
        "marker_id": r["request_id"], "kind": KIND_REQUEST, "lat": loc["lat"], "lng": loc["lng"],
        "label": f"{r.get('beneficiaries', 0)} people, {r.get('severity')}",
        "severity": r.get("severity"), "status": r.get("status"), "ref_id": r["request_id"],
    }


def _depot_marker(d: dict) -> Optional[dict]:
    if not _valid_coord(d.get("lat"), d.get("lng")):
        return None
    return {
        "marker_id": d["depot_id"], "kind": KIND_DEPOT, "lat": d["lat"], "lng": d["lng"],
        "label": f"{d.get('name', d['depot_id'])} depot", "severity": None, "status": None, "ref_id": d["depot_id"],
    }


def _delivery_marker(d: dict, severity_by_request: dict) -> Optional[dict]:
    drop = d.get("drop_location") or {}
    if not _valid_coord(drop.get("lat"), drop.get("lng")):
        return None
    where = drop.get("address") or d.get("request_id")
    return {
        "marker_id": d["delivery_id"], "kind": KIND_DELIVERY, "lat": drop["lat"], "lng": drop["lng"],
        "label": f"Delivery to {where}", "severity": severity_by_request.get(d.get("request_id")),
        "status": d.get("status"), "ref_id": d["delivery_id"],
    }


def build_markers(role: str, user_id: str, requests: list, depots: list, deliveries: list, filters: Optional[dict] = None) -> list:
    """Pure. Applies role visibility first, then the optional kind/severity/status filters."""
    filters = filters or {}
    severity_by_request = {r["request_id"]: r.get("severity") for r in requests}
    markers: list[Optional[dict]] = []

    if role in (ROLE.NGO, ROLE.REQUESTER):
        mine = requests if role == ROLE.NGO else [r for r in requests if r.get("requester_id") == user_id]
        markers += [_request_marker(r) for r in sorted(mine, key=lambda r: r["request_id"])]
    if role in (ROLE.NGO, ROLE.REQUESTER, ROLE.VOLUNTEER, ROLE.DONOR):
        markers += [_depot_marker(d) for d in sorted(depots, key=lambda d: d["depot_id"])]
    if role in (ROLE.NGO, ROLE.VOLUNTEER):
        mine_d = deliveries if role == ROLE.NGO else [d for d in deliveries if d.get("volunteer_id") == user_id]
        markers += [_delivery_marker(d, severity_by_request) for d in sorted(mine_d, key=lambda d: d["delivery_id"])]

    out = [m for m in markers if m is not None]
    for field in ("kind", "severity", "status"):
        if filters.get(field) is not None:
            out = [m for m in out if m[field] == filters[field]]
    return out


@endpoint
def get_markers(event: dict, caller: dict, deps: Deps):
    require_role(caller, ROLE.NGO, ROLE.VOLUNTEER, ROLE.REQUESTER, ROLE.DONOR)
    filters = validate_query(event.get("queryStringParameters"))
    role, uid = caller["role"], caller["user_id"]
    needs_requests = role in (ROLE.NGO, ROLE.REQUESTER, ROLE.VOLUNTEER)
    needs_deliveries = role in (ROLE.NGO, ROLE.VOLUNTEER)
    markers = build_markers(
        role, uid,
        requests=deps.list_requests() if needs_requests else [],
        depots=deps.list_depots(),
        deliveries=deps.list_deliveries(volunteer_id=uid if role == ROLE.VOLUNTEER else None, limit=1000) if needs_deliveries else [],
        filters=filters,
    )
    return deps.ok({"markers": markers})
