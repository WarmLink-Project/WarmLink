"""Record AI outcomes without exposing request content or blocking a response."""

import logging

from common import audit
from common.enums import AuditAction
from common.store import store

_LOG = logging.getLogger(__name__)


def record(actor: dict, action: AuditAction, entity_type: str, entity_id: str) -> None:
    try:
        store().transact([audit.entry(actor, action, entity_type, entity_id)])
    except Exception:
        _LOG.exception("Failed to record AI audit event")
