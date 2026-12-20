"""Pure demo dataset builder (architecture section 11.4). Owner: Maps-Ops.

EVERYTHING HERE IS DEMO DATA with fixed demonstration coordinates. It is never operational data.
No AWS, no clock: pass `now` in. Two profiles:

  default          exactly the section 11.4 dataset: 3 depots, 9 inventory records, 8 requests.
                   First simulation behaves as documented (blanket demand 100 vs 90 in stock, clothes 60 vs 50).
  with_deliveries  the default dataset plus a committed allocation (ALC-0001), 3 donation records, 7 deliveries
                   in every status, matching request/inventory bookkeeping, and an audit trail. For map and
                   dashboard demos only; it changes stock and request statuses, so do not use it for E2E-08.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from common.enums import (
    ALLOCATION_STATUS, AUDIT_ACTION, DELIVERY_STATUS as DS, DONATION_STATUS, REQUEST_STATUS as RS,
    RESOURCE_TYPE as RT, ROLE, SEVERITY as SV, SOLVER_USED, VERIFICATION_DECISION, VULNERABLE_GROUP as VG,
)
from operations.delivery_rules import STATUS_SEQUENCE

DEMO_NOTE = "DEMO DATA. Fixed demonstration coordinates and records, not operational data."
NGO_ID, DONOR_ID = "USR-3001", "USR-2001"
VOLUNTEERS = ("USR-4001", "USR-4002")

# depot_id -> (name, lat, lng)   (section 11.4)
DEPOTS = {
    "DEP-0001": ("Connaught Place", 28.6315, 77.2167),
    "DEP-0002": ("Rohini", 28.7380, 77.0822),
    "DEP-0003": ("Dwarka", 28.5921, 77.0460),
}
DEPOT_ORDER = tuple(DEPOTS)
RESOURCE_ORDER = (RT.BLANKETS, RT.WINTER_CLOTHES, RT.FOOD)
STOCK = {  # resource -> quantity per depot, in DEPOT_ORDER
    RT.BLANKETS: (40, 30, 20),
    RT.WINTER_CLOTHES: (25, 15, 10),
    RT.FOOD: (60, 40, 30),
}

# (id, area, lat, lng, people, severity, groups, items, status, requester, hours_ago, address)
# hours_ago = when the NGO decided (approved_at for APPROVED); pending requests: hours since creation.
_REQUESTS = [
    ("REQ-0001", "Old Delhi", 28.6562, 77.2410, 12, SV.HIGH, [VG.CHILDREN], [(RT.BLANKETS, 15), (RT.FOOD, 24)], RS.APPROVED, "USR-1001", 30, "Near Jama Masjid"),
    ("REQ-0002", "Yamuna Pushta", 28.6700, 77.2500, 40, SV.CRITICAL, [VG.HOMELESS, VG.CHILDREN], [(RT.BLANKETS, 40), (RT.WINTER_CLOTHES, 30)], RS.APPROVED, "USR-1002", 6, "Yamuna Pushta (demo address)"),
    ("REQ-0003", "Okhla", 28.5355, 77.2750, 8, SV.MEDIUM, [VG.ELDERLY], [(RT.WINTER_CLOTHES, 10)], RS.APPROVED, "USR-1001", 46, "Okhla (demo address)"),
    ("REQ-0004", "Mehrauli", 28.5244, 77.1855, 20, SV.HIGH, [VG.ELDERLY, VG.DISABLED], [(RT.BLANKETS, 25), (RT.FOOD, 40)], RS.APPROVED, "USR-1002", 12, "Mehrauli (demo address)"),
    ("REQ-0005", "Najafgarh", 28.6090, 76.9855, 15, SV.MEDIUM, [VG.CHILDREN], [(RT.FOOD, 30)], RS.PENDING_VERIFICATION, "USR-1001", 3, "Najafgarh (demo address)"),
    ("REQ-0006", "Shahdara", 28.6700, 77.2890, 6, SV.LOW, [], [(RT.FOOD, 8)], RS.PENDING_VERIFICATION, "USR-1002", 1, "Shahdara (demo address)"),
    ("REQ-0007", "Karol Bagh", 28.6519, 77.1909, 10, SV.HIGH, [VG.PREGNANT], [(RT.BLANKETS, 12)], RS.REJECTED, "USR-1001", 20, "Karol Bagh (demo address)"),
    ("REQ-0008", "Saket", 28.5245, 77.2066, 25, SV.HIGH, [VG.CHILDREN], [(RT.BLANKETS, 20), (RT.WINTER_CLOTHES, 20)], RS.APPROVED, "USR-1002", 2, "Saket (demo address)"),
]

# with_deliveries: the committed allocation ALC-0001 (request, resource, depot, quantity, priority_score).
# Uses all 90 blankets and all 50 clothes; REQ-0004 (blankets) and REQ-0008 (clothes) stay partly unmet.
_ALLOCATION = [
    ("REQ-0002", RT.BLANKETS, "DEP-0001", 40, 0.90),
    ("REQ-0002", RT.WINTER_CLOTHES, "DEP-0001", 25, 0.90),
    ("REQ-0002", RT.WINTER_CLOTHES, "DEP-0002", 5, 0.90),
    ("REQ-0001", RT.BLANKETS, "DEP-0002", 15, 0.70),
    ("REQ-0001", RT.FOOD, "DEP-0001", 24, 0.70),
    ("REQ-0008", RT.BLANKETS, "DEP-0003", 20, 0.68),
    ("REQ-0008", RT.WINTER_CLOTHES, "DEP-0003", 10, 0.68),
    ("REQ-0004", RT.BLANKETS, "DEP-0002", 15, 0.66),
    ("REQ-0004", RT.FOOD, "DEP-0002", 40, 0.66),
    ("REQ-0003", RT.WINTER_CLOTHES, "DEP-0002", 10, 0.50),
]

# (delivery number, request, depot, volunteer, final status)
_DELIVERIES = [
    (1, "REQ-0002", "DEP-0001", "USR-4001", DS.DELIVERED),
    (2, "REQ-0002", "DEP-0002", "USR-4002", DS.IN_TRANSIT),
    (3, "REQ-0001", "DEP-0002", "USR-4001", DS.PICKED_UP),
    (4, "REQ-0001", "DEP-0001", "USR-4002", DS.ACCEPTED),
    (5, "REQ-0008", "DEP-0003", "USR-4001", DS.ASSIGNED),
    (6, "REQ-0004", "DEP-0002", "USR-4002", DS.DELIVERED),
    (7, "REQ-0003", "DEP-0002", "USR-4001", DS.DELIVERED),
]

TABLES = ("requests", "donations", "inventory", "allocations", "deliveries", "audit", "idempotency", "counters")


@dataclass
class Dataset:
    tables: dict = field(default_factory=lambda: {t: [] for t in TABLES})
    counters: dict = field(default_factory=dict)   # prefix -> highest id issued (only values > 0)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def depot_records() -> list[dict]:
    """Depots in the shape Backend's common/depots.py exposes."""
    return [{"depot_id": i, "name": n, "lat": la, "lng": ln} for i, (n, la, ln) in DEPOTS.items()]


def _inv_id(resource: str, depot_id: str) -> str:
    return f"INV-{RESOURCE_ORDER.index(resource) * 3 + DEPOT_ORDER.index(depot_id) + 1:04d}"


def _request_status_from_items(items: list[dict], base: str) -> str:
    """Decision D1 applied to a request's quantities."""
    if all(i["quantity_delivered"] == i["quantity_requested"] for i in items):
        return RS.FULFILLED
    if all(i["quantity_allocated"] == i["quantity_requested"] for i in items):
        return RS.ALLOCATED
    if any(i["quantity_allocated"] > 0 for i in items):
        return RS.PARTIALLY_FULFILLED
    return base


def _build_requests(now: datetime) -> list[dict]:
    out = []
    for rid, area, lat, lng, people, sev, groups, items, status, requester, hours, address in _REQUESTS:
        decided = now - timedelta(hours=hours)
        approved = status == RS.APPROVED
        rejected = status == RS.REJECTED
        pending = status == RS.PENDING_VERIFICATION
        created = decided - timedelta(hours=1) if not pending else decided
        verification = None
        if approved or rejected:
            verification = {
                "decision": VERIFICATION_DECISION.APPROVE if approved else VERIFICATION_DECISION.REJECT,
                "verified_by": NGO_ID,
                "reason": "Demo seed: verified" if approved else "Demo seed: duplicate of an existing request",
                "decided_at": iso(decided),
            }
        out.append({
            "request_id": rid, "requester_id": requester,
            "description": f"{people} people in {area} need winter relief (demo record).",
            "language": "en",
            "location": {"lat": lat, "lng": lng, "address": address, "area_label": area},
            "beneficiaries": people, "vulnerable_groups": list(groups), "severity": sev,
            "items": [{"resource_type": t, "quantity_requested": q, "quantity_allocated": 0, "quantity_delivered": 0} for t, q in items],
            "image_keys": [], "ai_extraction": None,
            "status": status, "verification": verification,
            "approved_at": iso(decided) if approved else None,
            "version": 2 if (approved or rejected) else 1,
            "created_at": iso(created), "updated_at": iso(decided if not pending else created),
        })
    return out


def _build_inventory(now: datetime) -> list[dict]:
    out = []
    stamp = iso(now - timedelta(hours=72))
    for resource in RESOURCE_ORDER:
        for depot_id, qty in zip(DEPOT_ORDER, STOCK[resource]):
            name, lat, lng = DEPOTS[depot_id]
            out.append({
                "inventory_id": _inv_id(resource, depot_id), "resource_type": resource, "depot_id": depot_id,
                "depot_name": name, "location": {"lat": lat, "lng": lng}, "quantity_available": qty,
                "version": 1, "updated_at": stamp,
            })
    return out


def _lines() -> list[dict]:
    return [{"request_id": r, "resource_type": t, "inventory_id": _inv_id(t, d), "depot_id": d, "quantity": q,
             "priority_score": s, "explanation": None} for r, t, d, q, s in _ALLOCATION]


def build_dataset(now: datetime, with_deliveries: bool = False) -> Dataset:
    """`now` must be timezone-aware or naive UTC; only its wall-clock value is used."""
    ds = Dataset()
    requests = _build_requests(now)
    inventory = _build_inventory(now)
    ds.tables["requests"], ds.tables["inventory"] = requests, inventory
    ds.counters = {"REQ": len(requests), "INV": len(inventory), "DEP": len(DEPOTS)}
    if not with_deliveries:
        return ds

    by_request = {r["request_id"]: r for r in requests}
    inv_by_id = {i["inventory_id"]: i for i in inventory}
    audit: list[dict] = []

    def log(at: datetime, actor: str, role: str, action: str, entity_type: str, entity_id: str, details: dict):
        audit.append({"actor_id": actor, "actor_role": role, "action": action, "entity_type": entity_type,
                      "entity_id": entity_id, "details": details, "created_at": iso(at)})

    # request history
    for spec, r in zip(_REQUESTS, requests):
        log(datetime.fromisoformat(r["created_at"].replace("Z", "")), r["requester_id"], ROLE.REQUESTER,
            AUDIT_ACTION.REQUEST_CREATED, "REQUEST", r["request_id"], {"severity": r["severity"]})
        if r["verification"]:
            approved = r["status"] == RS.APPROVED
            log(datetime.fromisoformat(r["verification"]["decided_at"].replace("Z", "")), NGO_ID, ROLE.NGO,
                AUDIT_ACTION.REQUEST_APPROVED if approved else AUDIT_ACTION.REQUEST_REJECTED,
                "REQUEST", r["request_id"], {"reason": r["verification"]["reason"]})

    # donations: one per depot, equal to the initial stock the depot holds in the default dataset
    donations = []
    donated_at = now - timedelta(hours=72)
    for n, depot_id in enumerate(DEPOT_ORDER, start=1):
        donations.append({
            "donation_id": f"DON-{n:04d}", "donor_id": DONOR_ID, "depot_id": depot_id,
            "items": [{"resource_type": t, "quantity": STOCK[t][n - 1]} for t in RESOURCE_ORDER],
            "note": "Demo seed donation", "status": DONATION_STATUS.RECEIVED, "created_at": iso(donated_at),
        })
        log(donated_at, DONOR_ID, ROLE.DONOR, AUDIT_ACTION.DONATION_CREATED, "DONATION", f"DON-{n:04d}", {"depot_id": depot_id})

    # committed allocation: decrement stock, set quantity_allocated, apply D1
    committed_at = now - timedelta(minutes=200)
    lines = _lines()
    for line in lines:
        inv = inv_by_id[line["inventory_id"]]
        inv["quantity_available"] -= line["quantity"]
        inv["version"], inv["updated_at"] = 2, iso(committed_at)
        for item in by_request[line["request_id"]]["items"]:
            if item["resource_type"] == line["resource_type"]:
                item["quantity_allocated"] += line["quantity"]
    allocation = {"allocation_id": "ALC-0001", "created_by": NGO_ID, "solver_used": SOLVER_USED.GREEDY,
                  "fallback_used": False, "status": ALLOCATION_STATUS.COMMITTED, "lines": lines, "created_at": iso(committed_at)}
    for r in requests:
        if r["status"] == RS.APPROVED:
            r["status"] = _request_status_from_items(r["items"], r["status"])
            r["version"] += 1
            r["updated_at"] = iso(committed_at)
    log(committed_at, NGO_ID, ROLE.NGO, AUDIT_ACTION.ALLOCATION_COMMITTED, "ALLOCATION", "ALC-0001", {"lines": len(lines)})

    # deliveries: walk each one through the sequence up to its final status
    deliveries = []
    for n, request_id, depot_id, volunteer, final in _DELIVERIES:
        request = by_request[request_id]
        items = [{"resource_type": l["resource_type"], "quantity": l["quantity"]}
                 for l in lines if l["request_id"] == request_id and l["depot_id"] == depot_id]
        steps = STATUS_SEQUENCE[: STATUS_SEQUENCE.index(final) + 1]
        start = now - timedelta(minutes=180 - 10 * n)
        history, last = [], start
        for k, status in enumerate(steps):
            last = start + timedelta(minutes=20 * k)
            history.append({"status": status, "at": iso(last), "by": NGO_ID if k == 0 else volunteer})
        delivery_id = f"DEL-{n:04d}"
        name, plat, plng = DEPOTS[depot_id]
        loc = request["location"]
        deliveries.append({
            "delivery_id": delivery_id, "allocation_id": "ALC-0001", "request_id": request_id, "volunteer_id": volunteer,
            "depot_id": depot_id, "pickup_location": {"lat": plat, "lng": plng},
            "drop_location": {"lat": loc["lat"], "lng": loc["lng"], "address": loc["address"]},
            "items": items, "status": final, "status_history": history,
            # the key is a DEMO placeholder: no object exists in S3 for it
            "proof": {"s3_key": f"proof/{volunteer}/demo-{delivery_id}.jpg", "uploaded_at": iso(last)} if final == DS.DELIVERED else None,
            "notes": "Demo delivery", "created_at": iso(start), "updated_at": iso(last),
        })
        log(start, NGO_ID, ROLE.NGO, AUDIT_ACTION.DELIVERY_ASSIGNED, "DELIVERY", delivery_id,
            {"allocation_id": "ALC-0001", "request_id": request_id, "volunteer_id": volunteer, "depot_id": depot_id})
        for k in range(1, len(steps)):
            log(datetime.fromisoformat(history[k]["at"].replace("Z", "")), volunteer, ROLE.VOLUNTEER,
                AUDIT_ACTION.DELIVERY_STATUS_CHANGED, "DELIVERY", delivery_id,
                {"from": steps[k - 1], "to": steps[k], "request_id": request_id})
        if final == DS.DELIVERED:
            for item in items:
                for r_item in request["items"]:
                    if r_item["resource_type"] == item["resource_type"]:
                        r_item["quantity_delivered"] += item["quantity"]
            request["version"] += 1
            request["updated_at"] = iso(last)
    for r in requests:
        if r["status"] != RS.REJECTED and r["status"] != RS.PENDING_VERIFICATION:
            r["status"] = _request_status_from_items(r["items"], r["status"])

    audit.sort(key=lambda e: e["created_at"])      # stable: keeps creation order within a second
    for n, event in enumerate(audit, start=1):
        event["audit_id"] = f"AUD-{n:04d}"
    audit = [{"audit_id": e["audit_id"], **{k: v for k, v in e.items() if k != "audit_id"}} for e in audit]

    ds.tables.update(donations=donations, allocations=[allocation], deliveries=deliveries, audit=audit)
    ds.counters.update({"DON": len(donations), "ALC": 1, "DEL": len(deliveries), "AUD": len(audit)})
    return ds
