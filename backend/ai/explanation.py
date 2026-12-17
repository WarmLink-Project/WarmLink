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
_REQUEST_ID = re.compile(r"\bREQ-\d+\b", re.IGNORECASE)
_NUMBER = re.compile(r"[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+\-]?\d+)?%?|[+\-−]?\.\d+%?")
_CONTRACT_LABEL = re.compile(
    r"\b(?:GREEDY|MILP|HYBRID|BLANKETS|WINTER[_ ]CLOTHES|FOOD)\b",
    re.IGNORECASE,
)
_RANK = re.compile(r"\b(?:rank(?:s|ed|ing)?|position)\b", re.IGNORECASE)
_NUMBER_WORD = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|"
    r"first|second|third|fourth|fifth|half|twice|double|triple)\b",
    re.IGNORECASE,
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

    if any(match.upper() != facts["request_id"] for match in _REQUEST_ID.findall(text)):
        raise ValueError("Explanation refers to an unknown request")
    prose = _REQUEST_ID.sub("", text)
    if _RANK.search(prose) or _NUMBER_WORD.search(prose):
        raise ValueError("Explanation uses a rank or a spelled-out number")
    supplied_labels = {facts["solver_used"], facts["resource_type"]}
    if any(label.upper().replace(" ", "_") not in supplied_labels
           for label in _CONTRACT_LABEL.findall(prose)):
        raise ValueError("Explanation names an unsupported resource or solver")
    supplied = {Decimal(str(facts[field])) for field in ("priority_score", *_QUANTITIES)}
    for token in _NUMBER.findall(prose):
        if token.endswith("%") or Decimal(token.replace(",", "").replace("−", "-")) not in supplied:
            raise ValueError("Explanation contains an unsupported number")
    if len(re.split(r"(?<=[.!?])\s+", text.strip())) > 2:
        raise ValueError("Explanation exceeds two sentences")
    return text.strip()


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
