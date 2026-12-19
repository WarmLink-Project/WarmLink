"""Extract structured relief request details with a deterministic fallback."""

import json
import os
import re

from ai.audit_log import record
from ai.bedrock_client import converse_json
from ai.mock_responses import fallback_extraction, mock_extraction
from ai.prompts import EXTRACTION_SYSTEM
from common import config, storage
from common.demo_users import DEMO_USERS
from common.enums import AuditAction, ResourceType, VulnerableGroup
from common.errors import Forbidden
from common.validation import validate

_IMAGE_LIMIT = 3 * 1024 * 1024
_IMAGE_FORMATS = {"image/jpeg": "jpeg", "image/png": "png", "image/webp": "webp"}
_IMAGE_NOTE = " Oversized evidence was skipped."
EXTRACT_REQUEST_SCHEMA = {
    "type": "object",
    "required": ["description", "language"],
    "additionalProperties": False,
    "properties": {
        "description": {"type": "string", "minLength": 10, "maxLength": 2000},
        "language": {"type": "string", "pattern": "^[a-zA-Z]{2}$", "minLength": 2, "maxLength": 2},
        "image_keys": {"type": "array", "maxItems": 3, "items": {"type": "string", "minLength": 1}},
    },
}
_COUNT_LABELS = {
    "beneficiaries": r"people|persons?|beneficiaries|individuals?",
    "BLANKETS": r"blankets?",
    "WINTER_CLOTHES": r"(?:sets? of )?winter (?:clothes|clothing)",
    "FOOD": r"(?:food(?: packs?| parcels?| portions?| kits?)?|meals?)",
}


def _load_images(keys: list[str], limit: int, images: list[dict]) -> bool:
    skipped = False
    for key in keys:
        response = storage._s3().get_object(Bucket=config.uploads_bucket(), Key=key)
        body = response["Body"]
        try:
            if response["ContentLength"] > limit:
                skipped = True
                continue
            image_format = _IMAGE_FORMATS[response["ContentType"]]
            content = body.read(limit + 1)
            if len(content) > limit:
                skipped = True
                continue
            if not content or len(content) != response["ContentLength"]:
                raise ValueError("Incomplete evidence image")
            images.append({"image": {"format": image_format, "source": {"bytes": content}}})
        finally:
            body.close()
    return skipped


def _confirmed_counts(description: str, field: str) -> set[int]:
    labels = _COUNT_LABELS[field]
    # Exclude the tails of decimals, ranges, and signed quantities.
    pattern = rf"(?<![\w.,+\-–—/])(\d{{1,6}})\s+(?:{labels})\b"
    counts = set()
    for match in re.finditer(pattern, description, flags=re.IGNORECASE):
        prefix = description[:match.start()].rstrip()
        if re.search(r"(?:\b(?:about|around|approximately|roughly|maybe|possibly|up to|at least|"
                     r"at most|more than|fewer than|less than)\b|\d\s*(?:[-–—]|\bto|\b(?:and|or)|/))$",
                     prefix, flags=re.IGNORECASE):
            continue
        counts.add(int(match[1]))
    return counts


def _normalize(result: dict, description: str) -> dict:
    confidence = result.get("confidence")
    if type(confidence) in (int, float) and float("-inf") < confidence < float("inf"):
        result["confidence"] = max(0, min(1, confidence))
    if isinstance(result.get("vulnerable_groups"), list):
        result["vulnerable_groups"] = [
            group for group in result["vulnerable_groups"]
            if not isinstance(group, str) or group in tuple(VulnerableGroup)
        ]
    if isinstance(result.get("items"), list):
        result["items"] = [
            item for item in result["items"]
            if not isinstance(item, dict) or not isinstance(item.get("resource_type"), str)
            or item["resource_type"] in tuple(ResourceType)
        ]

    validate(result, "ai.extraction.schema.json")
    beneficiaries = result["beneficiaries"]
    items = result["items"]
    if beneficiaries not in _confirmed_counts(description, "beneficiaries"):
        result["beneficiaries"] = None
    result["items"] = [
        {"resource_type": item["resource_type"], "quantity": int(item["quantity"])}
        for item in items
        if item["quantity"] in _confirmed_counts(description, item["resource_type"])
    ]
    removed_count = (
        beneficiaries != result["beneficiaries"] or len(items) != len(result["items"])
    )
    if result["beneficiaries"] is not None:
        result["beneficiaries"] = int(result["beneficiaries"])
    if removed_count or result["beneficiaries"] is None or not result["items"] or result["confidence"] < 0.7:
        result["requires_human_verification"] = True
    if removed_count or re.search(r"\d", result["summary"]):
        result["summary"] = "Review the extracted details and confirm the quantities."
    return result


def extract(description: str, language: str, image_keys: list[str] | None, user_id: str) -> tuple[dict, str]:
    """Return an extraction and its source after validating the caller's evidence keys."""
    keys = [] if image_keys is None else image_keys
    validate({"description": description, "language": language, "image_keys": keys}, EXTRACT_REQUEST_SCHEMA)
    prefix = f"evidence/{user_id}/"
    if any(
        not key.startswith(prefix) or key == prefix or {".", ".."}.intersection(key.split("/"))
        for key in keys
    ):
        raise Forbidden("Evidence images must belong to the caller")

    if os.getenv("AI_MODE", "bedrock") == "mock":
        return validate(mock_extraction(), "ai.extraction.schema.json"), "BEDROCK"

    skipped = False
    try:
        images = []
        if keys:
            limit = min(_IMAGE_LIMIT, int(os.getenv("AI_MAX_IMAGE_BYTES", str(_IMAGE_LIMIT))))
            if limit <= 0:
                raise ValueError("AI_MAX_IMAGE_BYTES must be positive")
            skipped = _load_images(keys, limit, images)
        user_text = json.dumps({"language": language, "description": description}, ensure_ascii=False)
        result = _normalize(converse_json(EXTRACTION_SYSTEM, user_text, images), description)
        source = "BEDROCK"
    except Exception:
        result = fallback_extraction()
        source = "FALLBACK"
        actor = DEMO_USERS.get(user_id)
        if actor is not None:
            record(actor, AuditAction.AI_FALLBACK_USED, "AI_EXTRACTION", user_id)

    if skipped:
        result["summary"] = result["summary"][:300 - len(_IMAGE_NOTE)] + _IMAGE_NOTE
    return validate(result, "ai.extraction.schema.json"), source
