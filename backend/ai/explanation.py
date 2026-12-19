"""Explain an existing allocation using only the supplied facts."""

from decimal import Decimal
import json
from math import isfinite
import os
import re

from ai.bedrock_client import converse_json
from ai.prompts import EXPLANATION_SYSTEM
from common.enums import ResourceType, SolverUsed
from common.errors import ValidationFailed
from common.validation import validate

_QUANTITIES = ("requested_quantity", "allocated_quantity", "available_quantity")
_FACTS_SCHEMA = {
    "type": "object",
    "required": ["request_id", "resource_type", "priority_score", "solver_used", *_QUANTITIES],
    "additionalProperties": False,
    "properties": {
        "request_id": {"type": "string", "pattern": "^REQ-[0-9]{4}$", "minLength": 8, "maxLength": 8},
        "resource_type": {"enum": [resource.value for resource in ResourceType]},
        "priority_score": {"type": "number"},
        "solver_used": {"enum": [solver.value for solver in SolverUsed]},
        **{field: {"type": "integer", "minimum": 0} for field in _QUANTITIES},
    },
}
# Match whole statements so each captured number has exactly one meaning.
_NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
_PRIORITY_SENTENCE = r"{request_id} had a priority score of {priority_score}\. "
_ALLOCATION_SENTENCES = (
    r"{solver_used} allocated {allocated_quantity} of the {requested_quantity} requested {resource_type}"
    r"(?: from {available_quantity} available)?(?: for {request_id})?\.",
    r"It requested {requested_quantity} {resource_type}, and the {solver_used} solver "
    r"allocated {allocated_quantity} from {available_quantity} available\.",
)


def _template(facts: dict) -> str:
    request_id = facts["request_id"]
    resource = facts["resource_type"]
    solver = facts["solver_used"]
    explanation = (
        f"{request_id} had a priority score of {facts['priority_score']}. "
        f"It requested {facts['requested_quantity']} {resource}, and the {solver} solver "
        f"allocated {facts['allocated_quantity']} from {facts['available_quantity']} available."
    )
    if len(explanation) > 400:
        return f"See the {solver} allocation details for {request_id} and {resource}."
    return explanation


def _validate_explanation(text, facts: dict) -> str:
    if not isinstance(text, str) or len(text) > 400 or not text.strip():
        raise ValueError("Expected a nonempty explanation of at most 400 characters")

    text = text.strip()
    fields = {field: f"(?P<{field}>{_NUMBER})" for field in ("priority_score", *_QUANTITIES)}
    for field in ("request_id", "resource_type", "solver_used"):
        fields[field] = re.escape(facts[field])

    # "It requested" is only meaningful after the sentence naming the request.
    allocation, with_pronoun = _ALLOCATION_SENTENCES
    patterns = (allocation, _PRIORITY_SENTENCE + allocation, _PRIORITY_SENTENCE + with_pronoun)
    for pattern in patterns:
        match = re.fullmatch(pattern.format_map(fields), text, re.IGNORECASE)
        if match is None:
            continue
        if all(
            Decimal(value.replace(",", "")) == Decimal(str(facts[field]))
            for field, value in match.groupdict().items()
            if value is not None
        ):
            return text
        break
    raise ValueError("Explanation does not unambiguously match the allocation facts")


def explain(facts: dict) -> tuple[str, str]:
    """Return an explanation and its BEDROCK or TEMPLATE source."""
    validate(facts, _FACTS_SCHEMA)
    if facts["allocated_quantity"] > facts["requested_quantity"]:
        raise ValidationFailed(details=[
            {"field": "allocated_quantity", "issue": "must not exceed requested_quantity"}
        ])
    score = facts["priority_score"]
    if isinstance(score, float) and not isfinite(score):
        raise ValidationFailed(details=[{"field": "priority_score", "issue": "must be finite"}])

    normalized = dict(facts, **{field: int(facts[field]) for field in _QUANTITIES})
    if os.getenv("AI_MODE", "bedrock") != "mock":
        try:
            result = converse_json(EXPLANATION_SYSTEM, json.dumps(normalized, allow_nan=False), [])
            return _validate_explanation(result.get("explanation"), normalized), "BEDROCK"
        except Exception:
            pass
    return _template(normalized), "TEMPLATE"
