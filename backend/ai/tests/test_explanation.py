from copy import deepcopy
import json
from unittest.mock import Mock

import pytest
from botocore.exceptions import ReadTimeoutError

from ai.explanation import explain
from common.errors import ValidationFailed


@pytest.fixture
def facts():
    return {
        "request_id": "REQ-0001",
        "resource_type": "BLANKETS",
        "priority_score": 78.5,
        "requested_quantity": 20,
        "allocated_quantity": 12,
        "available_quantity": 12,
        "solver_used": "MILP",
    }


@pytest.fixture
def bedrock(monkeypatch):
    client = Mock()
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    monkeypatch.setattr("ai.bedrock_client._client", lambda: client)
    return client


def respond(client, text):
    client.converse.return_value = {
        "stopReason": "end_turn",
        "output": {"message": {"content": [{"text": json.dumps({"explanation": text})}]}},
    }


@pytest.mark.parametrize("allocated", [20, 12, 0])
def test_bedrock_explains_complete_partial_and_zero_allocation(facts, bedrock, allocated):
    facts.update(allocated_quantity=allocated, available_quantity=allocated)
    before = deepcopy(facts)
    explanation = (
        f"REQ-0001 had a priority score of 78.5. MILP allocated {allocated} of the "
        f"20 requested BLANKETS from {allocated} available."
    )
    respond(bedrock, explanation)

    assert explain(facts) == (explanation, "BEDROCK")
    message, = bedrock.converse.call_args.kwargs["messages"]
    assert json.loads(message["content"][0]["text"]) == before
    assert facts == before


@pytest.mark.parametrize("text", [
    "MILP allocated 21 BLANKETS.",
    "GREEDY allocated 12 BLANKETS.",
    "MILP allocated 12 FOOD.",
    "MILP allocated -12 BLANKETS.",
    "MILP allocated 12% of the request.",
    "REQ-0012 received BLANKETS.",
    "REQ-0001 ranked 12.",
    "MILP allocated thirty BLANKETS.",
    "A" * 401,
    "   ",
    None,
])
def test_invalid_model_output_uses_template(facts, bedrock, text):
    respond(bedrock, text)

    explanation, source = explain(facts)

    assert source == "TEMPLATE"
    assert "priority score of 78.5" in explanation
    assert "allocated 12 from 12 available" in explanation
    assert "rank" not in explanation


def test_timeout_returns_same_template_as_offline_mock(facts, bedrock, monkeypatch):
    bedrock.converse.side_effect = ReadTimeoutError(endpoint_url="https://bedrock.test")

    fallback = explain(facts)
    monkeypatch.setenv("AI_MODE", "mock")

    assert fallback == explain(facts)
    assert fallback[1] == "TEMPLATE"
    bedrock.converse.assert_called_once()


@pytest.mark.parametrize("allocated", [-1, 1.5, True, 21])
def test_invalid_quantities_are_rejected_before_bedrock(facts, bedrock, allocated):
    facts["allocated_quantity"] = allocated

    with pytest.raises(ValidationFailed):
        explain(facts)

    bedrock.converse.assert_not_called()


@pytest.mark.parametrize("text", [
    "MILP allocated 20 of the 12 requested BLANKETS for REQ-0001.",
    "MILP allocated 12 of the 20 requested BLANKETS from 20 available.",
    "REQ-0001 had a priority score of 12. MILP allocated 12 of the 20 requested BLANKETS.",
    "REQ-0001 had a priority score of 78.5. It requested 12 BLANKETS, and the MILP solver "
    "allocated 20 from 12 available.",
    "For REQ-0001, the MILP BLANKETS numbers were 12, 20, and 12.",
    "MILP allocated 12 of the 20 requested BLANKETS. All demand was fulfilled.",
])
def test_incorrect_or_unverifiable_fact_associations_use_template(facts, bedrock, text):
    respond(bedrock, text)

    assert explain(facts) == (
        "REQ-0001 had a priority score of 78.5. It requested 20 BLANKETS, and the MILP solver "
        "allocated 12 from 12 available.",
        "TEMPLATE",
    )


def test_correctly_associated_template_wording_is_accepted(facts, bedrock):
    text = (
        "REQ-0001 had a priority score of 78.5. It requested 20 BLANKETS, and the MILP solver "
        "allocated 12 from 12 available."
    )
    respond(bedrock, text)

    assert explain(facts) == (text, "BEDROCK")
