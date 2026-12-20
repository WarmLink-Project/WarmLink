"""Inventory reads (section 7.7)."""
from common import repo
from common.auth import require_roles
from common.enums import ResourceType, Role
from common.errors import NotFound
from common.responses import success
from common.validation import check_id, listing


@require_roles(Role.NGO, Role.DONOR)
def list_(event, user):
    records = repo.list_inventory()
    totals = {t.value: sum(r["quantity_available"] for r in records if r["resource_type"] == t)
              for t in ResourceType}
    return success({**listing(event, records), "totals": totals})


@require_roles(Role.NGO, Role.DONOR)
def get(event, user):
    record = repo.get_inventory(check_id(event["path_params"]["id"], "INV"))
    if record is None:
        raise NotFound("Inventory record not found")
    return success(record)


ROUTES = {"GET /api/v1/inventory": list_, "GET /api/v1/inventory/{id}": get}
