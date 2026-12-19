from common import repo
from common.auth import require_roles
from common.enums import AuditAction, Role
from common.responses import success
from common.validation import listing, query_choice, query_params


@require_roles(Role.NGO)
def list_(event, user):
    action = query_choice(event, "action", AuditAction)
    entity_id = query_params(event).get("entity_id")
    items = [a for a in repo.list_audit()
             if (action is None or a["action"] == action) and (entity_id is None or a["entity_id"] == entity_id)]
    return success(listing(event, items))


ROUTES = {"GET /api/v1/audit": list_}
