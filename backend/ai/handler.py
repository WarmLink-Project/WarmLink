"""Authenticated API Gateway routes for AI extraction and explanations."""

import os

from ai.audit_log import record
from ai.explanation import explain
from ai.extraction import EXTRACT_REQUEST_SCHEMA, extract
from common.auth import require_roles
from common.enums import AuditAction, Role
from common.responses import success
from common.router import router
from common.validation import parse_body, read_json


@require_roles(Role.REQUESTER, Role.NGO)
def extract_request(event: dict, user: dict) -> dict:
    body = parse_body(event, EXTRACT_REQUEST_SCHEMA)
    extraction, source = extract(
        body["description"], body["language"], body.get("image_keys"), user["user_id"]
    )
    if source == "BEDROCK" and os.getenv("AI_MODE", "bedrock") != "mock":
        record(user, AuditAction.AI_EXTRACTION_RUN, "AI_EXTRACTION", user["user_id"])
    return success({"extraction": extraction, "source": source})


@require_roles(Role.NGO)
def explain_allocation(event: dict, user: dict) -> dict:
    facts = read_json(event)
    explanation, source = explain(facts)
    if source == "TEMPLATE" and os.getenv("AI_MODE", "bedrock") != "mock":
        record(user, AuditAction.AI_FALLBACK_USED, "ALLOCATION_EXPLANATION", facts["request_id"])
    return success({"explanation": explanation, "source": source})


handler = router({
    "POST /api/v1/ai/extract": extract_request,
    "POST /api/v1/ai/explain-allocation": explain_allocation,
})
