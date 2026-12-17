"""Fixed extraction data for the offline demo and fallback."""

from copy import deepcopy

_MOCK = {
    "beneficiaries": 12,
    "items": [
        {"resource_type": "BLANKETS", "quantity": 15},
        {"resource_type": "FOOD", "quantity": 24},
    ],
    "vulnerable_groups": ["CHILDREN"],
    "severity": "HIGH",
    "confidence": 0.86,
    "requires_human_verification": False,
    "summary": "12 people including children without blankets or food.",
}


def mock_extraction() -> dict:
    return deepcopy(_MOCK)


def fallback_extraction() -> dict:
    return {
        "beneficiaries": None,
        "items": [],
        "vulnerable_groups": [],
        "severity": "MEDIUM",
        "confidence": 0,
        "requires_human_verification": True,
        "summary": "Automatic extraction is unavailable. Fill in the request manually.",
    }
