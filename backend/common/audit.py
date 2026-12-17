from common.ids import next_id
from common.store import Put
from common.timeutil import now


def entry(actor: dict, action: str, entity_type: str, entity_id: str, details: dict | None = None) -> Put:
    """Returns a write to include in the same transaction as the change it records."""
    return Put("audit", {
        "audit_id": next_id("AUD"), "actor_id": actor["user_id"], "actor_role": actor["role"],
        "action": str(action), "entity_type": entity_type, "entity_id": entity_id,
        "details": details or {}, "created_at": now(),
    }, new=True)
