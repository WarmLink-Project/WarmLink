from io import BytesIO
import json
from unittest.mock import Mock

from botocore.exceptions import ReadTimeoutError
import pytest

from ai.extraction import extract
from ai.mock_responses import mock_extraction
from common.errors import Forbidden, ValidationFailed
from common.validation import validate

USER = "USR-1001"
DESCRIPTION = "There are 12 people including children. Please send 15 blankets and 24 meals."


@pytest.fixture
def aws(monkeypatch):
    bedrock, s3, audit_store = Mock(), Mock(), Mock()
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    monkeypatch.setenv("BEDROCK_REGION", "us-east-1")
    monkeypatch.setenv("UPLOADS_BUCKET", "test-evidence")
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.delenv("AI_MAX_IMAGE_BYTES", raising=False)
    monkeypatch.setattr("ai.audit_log.store", lambda: audit_store)
    monkeypatch.setattr("ai.audit_log.audit.entry", Mock(return_value="audit write"))
    clients = {"bedrock-runtime": bedrock, "s3": s3}
    factory = Mock(side_effect=lambda service, **kwargs: clients[service])
    monkeypatch.setattr("boto3.client", factory)
    monkeypatch.setattr("common.storage._s3", lambda: factory("s3"))
    return bedrock, s3, audit_store, factory


def respond(bedrock, value, *, raw=False, fenced=False):
    text = value if raw else json.dumps(value)
    if fenced:
        text = f"```json\n{text}\n```"
    bedrock.converse.return_value = {
        "stopReason": "end_turn",
        "output": {"message": {"content": [{"text": text}]}},
    }


def test_text_and_owned_s3_image_use_converse(aws):
    bedrock, s3, audit_store, factory = aws
    respond(bedrock, mock_extraction(), fenced=True)
    image = BytesIO(b"image")
    s3.get_object.return_value = {"ContentLength": 5, "ContentType": "image/png", "Body": image}
    key = f"evidence/{USER}/proof.png"

    result, source = extract(DESCRIPTION, "en", [key], USER)

    assert source == "BEDROCK"
    assert result["beneficiaries"] == 12
    assert [item["quantity"] for item in result["items"]] == [15, 24]
    s3.get_object.assert_called_once_with(Bucket="test-evidence", Key=key)
    assert image.closed
    call = bedrock.converse.call_args.kwargs
    assert call["modelId"] == "test-model"
    content = call["messages"][0]["content"]
    assert json.loads(content[0]["text"])["description"] == DESCRIPTION
    assert content[1]["image"] == {"format": "png", "source": {"bytes": b"image"}}
    client_options = factory.call_args.kwargs
    assert client_options["region_name"] == "us-east-1"
    config = client_options["config"]
    assert (config.connect_timeout, config.read_timeout, config.retries) == (
        3, 20, {"total_max_attempts": 1}
    )
    audit_store.transact.assert_not_called()


def test_uncertain_information_does_not_become_numbers(aws):
    bedrock, *_ = aws
    output = mock_extraction()
    output["confidence"] = 0.4
    output["items"][0]["quantity"] = 20
    respond(bedrock, output)

    result, source = extract(
        "Maybe 12 people need between 10 and 20 blankets and around 24 meals.", "en", None, USER
    )

    assert source == "BEDROCK"
    assert result["beneficiaries"] is None
    assert result["items"] == []
    assert result["requires_human_verification"] is True


@pytest.mark.parametrize("value", [
    "{broken JSON",
    "[]",
    '{"confidence": NaN}',
    json.dumps({"beneficiaries": 12}),
    json.dumps(dict(mock_extraction(), items=[{"resource_type": "FOOD", "quantity": "24"}])),
])
def test_malformed_or_schema_invalid_output_falls_back(aws, value):
    bedrock, _, audit_store, _ = aws
    respond(bedrock, value, raw=True)

    result, source = extract(DESCRIPTION, "en", [], USER)

    assert source == "FALLBACK"
    validate(result, "ai.extraction.schema.json")
    assert result["beneficiaries"] is None
    assert result["items"] == []
    assert result["confidence"] == 0
    assert result["requires_human_verification"] is True
    audit_store.transact.assert_called_once_with(["audit write"])


def test_timeout_fallback_is_deterministic(aws):
    bedrock, _, audit_store, _ = aws
    bedrock.converse.side_effect = ReadTimeoutError(endpoint_url="https://bedrock.test")

    first = extract(DESCRIPTION, "en", [], USER)
    second = extract(DESCRIPTION, "en", [], USER)

    assert first == second
    assert first[1] == "FALLBACK"
    assert bedrock.converse.call_count == audit_store.transact.call_count == 2


@pytest.mark.parametrize("reported_size", [4, 8])
def test_configured_limit_skips_oversized_image(aws, monkeypatch, reported_size):
    bedrock, s3, *_ = aws
    monkeypatch.setenv("AI_MAX_IMAGE_BYTES", "4")
    respond(bedrock, mock_extraction())
    image = Mock(wraps=BytesIO(b"oversize"))
    s3.get_object.return_value = {"ContentLength": reported_size, "ContentType": "image/png", "Body": image}

    result, source = extract(DESCRIPTION, "en", [f"evidence/{USER}/large.png"], USER)

    assert source == "BEDROCK"
    assert "Oversized evidence was skipped." in result["summary"]
    assert len(bedrock.converse.call_args.kwargs["messages"][0]["content"]) == 1
    if reported_size > 4:
        image.read.assert_not_called()
    else:
        image.read.assert_called_once_with(5)
    image.close.assert_called_once()


@pytest.mark.parametrize("key", ["evidence/USR-1002/proof.png", "evidence/USR-1001/../USR-1002/image.png"])
def test_other_users_evidence_is_forbidden_before_aws_calls(aws, key):
    *_, factory = aws
    with pytest.raises(Forbidden):
        extract(DESCRIPTION, "en", [key], USER)
    factory.assert_not_called()


@pytest.mark.parametrize("description, language, keys", [
    ("short", "en", []),
    (DESCRIPTION, "eng", []),
    (DESCRIPTION, "en", [f"evidence/{USER}/proof.png"] * 4),
])
def test_request_validation_runs_before_aws_calls(aws, description, language, keys):
    *_, factory = aws
    with pytest.raises(ValidationFailed):
        extract(description, language, keys, USER)
    factory.assert_not_called()


def test_mock_mode_returns_fixed_independent_payloads_without_aws(aws, monkeypatch):
    *_, factory = aws
    monkeypatch.setenv("AI_MODE", "mock")
    expected = mock_extraction()
    first, source = extract(DESCRIPTION, "en", [f"evidence/{USER}/proof.png"], USER)
    assert first == expected
    assert source == "BEDROCK"
    first["items"].clear()
    assert extract(DESCRIPTION, "en", [], USER) == (expected, "BEDROCK")
    factory.assert_not_called()
