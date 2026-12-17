"""Donations credit inventory immediately (section 7.6, decision D3)."""
from common import audit, idempotency, repo
from common.auth import require_roles
from common.depots import DEPOTS
from common.enums import AuditAction, DonationStatus, Role
from common.errors import NotFound, ValidationFailed
from common.ids import next_id
from common.responses import success
from common.store import Put
from common.timeutil import now
from common.validation import listing, parse_body


@require_roles(Role.DONOR)
def create(event, user):
    body = parse_body(event, "donation.schema.json#/$defs/create")
    types = [i["resource_type"] for i in body["items"]]
    if len(types) != len(set(types)):
        raise ValidationFailed(details=[{"field": "items", "issue": "resource_type must be distinct"}])

    def build():
        if body["depot_id"] not in DEPOTS:
            raise NotFound("Depot not found")
        stock = {(i["resource_type"], i["depot_id"]): i["inventory_id"] for i in repo.list_inventory()}
        items = [{"resource_type": i["resource_type"], "quantity": int(i["quantity"])} for i in body["items"]]
        credits = []
        for item in items:
            inventory_id = stock.get((item["resource_type"], body["depot_id"]))
            if inventory_id is None:
                raise NotFound("Inventory record not found; has the demo data been seeded?")
            credits.append(repo.credit_inventory(inventory_id, item["quantity"]))
        donation = {
            "donation_id": next_id("DON"), "donor_id": user["user_id"], "depot_id": body["depot_id"],
            "items": items, "note": body.get("note", ""), "status": DonationStatus.RECEIVED.value,
            "created_at": now(),
        }
        log = audit.entry(user, AuditAction.DONATION_CREATED, "DONATION", donation["donation_id"])
        return donation, "Donation received", [*credits, Put("donations", donation, new=True), log]

    return idempotency.create(event, user, body, build)


@require_roles(Role.DONOR, Role.NGO)
def list_(event, user):
    donor = user["user_id"] if user["role"] == Role.DONOR else None
    return success(listing(event, repo.list_donations(donor)))


ROUTES = {"POST /api/v1/donations": create, "GET /api/v1/donations": list_}
