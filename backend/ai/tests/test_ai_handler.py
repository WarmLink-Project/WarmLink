import json
from unittest.mock import Mock

from botocore.exceptions import ReadTimeoutError
import pytest

from ai.handler import handler
from ai.mock_responses import mock_extraction
from common.auth import issue_token
from common.demo_users import DEMO_USERS
from common.validation import validate

EXTRACT = "/api/v1/ai/extract"
EXPLAIN = "/api/v1/ai/explain-allocation"
DESCRIPTION = "12 people including children need 15 blankets and 24 meals."
EXTRACTION_REQUEST = {"description": DESCRIPTION, "language": "en"}
EXPLANATION_REQUEST = {
    "request_id": "REQ-0001", "resource_type": "BLANKETS", "priority_score": 78.5,
    "requested_quantity": 20, "allocated_quantity": 12, "available_quantity": 12,
    "solver_used": "MILP",
}


@pytest.fixture
def services(monkeypatch):
    client, audit_store = Mock(), Mock()
    audit_entry = Mock(side_effect=lambda actor, action, entity_type, entity_id: (
        actor["user_id"], str(action), entity_type, entity_id
    ))
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.delenv("JWT_SECRET_PARAM", raising=False)
    monkeypatch.setenv("JWT_SECRET", "test-secret-for-local-handler-tests-only")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    monkeypatch.setattr("ai.bedrock_client._client", lambda: client)
    monkeypatch.setattr("ai.audit_log.store", lambda: audit_store)
    monkeypatch.setattr("ai.audit_log.audit.entry", audit_entry)
    return client, audit_store


def invoke(path, body, user_id="USR-3001"):
    headers = {}
    if user_id is not None:
        headers["Authorization"] = f"Bearer {issue_token(DEMO_USERS[user_id])}"
    response = handler({
        "httpMethod": "POST", "path": path, "headers": headers,
        "body": body if isinstance(body, str) else json.dumps(body),
    })
    return response["statusCode"], json.loads(response["body"])


@pytest.mark.parametrize("user_id", ["USR-1001", "USR-3001"])
def test_mock_extraction_for_allowed_roles(services, monkeypatch, user_id):
    client, audit_store = services
    monkeypatch.setenv("AI_MODE", "mock")

    status, response = invoke(EXTRACT, EXTRACTION_REQUEST, user_id)

    assert status == 200
    assert response == {
        "success": True, "message": "Success",
        "data": {"source": "BEDROCK", "extraction": mock_extraction()},
    }
    client.converse.assert_not_called()
    audit_store.transact.assert_not_called()


def test_mock_explanation_for_ngo(services, monkeypatch):
    client, audit_store = services
    monkeypatch.setenv("AI_MODE", "mock")

    status, response = invoke(EXPLAIN, EXPLANATION_REQUEST)

    assert status == 200
    assert response["success"] is True
    assert set(response["data"]) == {"explanation", "source"}
    assert response["data"]["source"] == "TEMPLATE"
    assert "allocated 12 from 12 available" in response["data"]["explanation"]
    client.converse.assert_not_called()
    audit_store.transact.assert_not_called()


@pytest.mark.parametrize("path, user_id, code, error", [
    (EXTRACT, None, 401, "UNAUTHENTICATED"),
    (EXPLAIN, None, 401, "UNAUTHENTICATED"),
    (EXTRACT, "USR-2001", 403, "FORBIDDEN"),
    (EXTRACT, "USR-4001", 403, "FORBIDDEN"),
    (EXPLAIN, "USR-1001", 403, "FORBIDDEN"),
    (EXPLAIN, "USR-2001", 403, "FORBIDDEN"),
])
def test_role_permissions(services, path, user_id, code, error):
    client, audit_store = services
    status, response = invoke(path, {}, user_id)

    assert (status, response["error"]["code"]) == (code, error)
    client.converse.assert_not_called()
    audit_store.transact.assert_not_called()


@pytest.mark.parametrize("path, body", [
    (EXTRACT, "{"),
    (EXTRACT, dict(EXTRACTION_REQUEST, description="short")),
    (EXTRACT, dict(EXTRACTION_REQUEST, language="eng")),
    (EXTRACT, dict(EXTRACTION_REQUEST, image_keys=None)),
    (EXTRACT, dict(EXTRACTION_REQUEST, extra=True)),
    (EXPLAIN, "{"),
    (EXPLAIN, []),
    (EXPLAIN, dict(EXPLANATION_REQUEST, rank=1)),
    (EXPLAIN, dict(EXPLANATION_REQUEST, allocated_quantity=21)),
])
def test_invalid_requests(services, path, body):
    client, audit_store = services
    status, response = invoke(path, body)

    assert (status, response["error"]["code"]) == (400, "VALIDATION_ERROR")
    client.converse.assert_not_called()
    audit_store.transact.assert_not_called()


def test_extract_rejects_another_users_evidence(services):
    status, response = invoke(
        EXTRACT, dict(EXTRACTION_REQUEST, image_keys=["evidence/USR-1002/image.png"]), "USR-1001"
    )

    assert (status, response["error"]["code"]) == (403, "FORBIDDEN")
    client, audit_store = services
    client.converse.assert_not_called()
    audit_store.transact.assert_not_called()


@pytest.mark.parametrize("path, body, source, event_type, entity_id", [
    (EXTRACT, EXTRACTION_REQUEST, "FALLBACK", "AI_EXTRACTION", "USR-3001"),
    (EXPLAIN, EXPLANATION_REQUEST, "TEMPLATE", "ALLOCATION_EXPLANATION", "REQ-0001"),
])
def test_bedrock_failure_returns_200_and_one_audit_event(services, path, body, source, event_type, entity_id):
    client, audit_store = services
    client.converse.side_effect = ReadTimeoutError(endpoint_url="https://bedrock.test")

    status, response = invoke(path, body)

    assert status == 200
    assert response["success"] is True
    assert response["data"]["source"] == source
    if path == EXTRACT:
        extraction = response["data"]["extraction"]
        validate(extraction, "ai.extraction.schema.json")
        assert extraction["beneficiaries"] is None
        assert extraction["requires_human_verification"] is True
    else:
        assert "allocated 12 from 12 available" in response["data"]["explanation"]
    audit_store.transact.assert_called_once_with([
        ("USR-3001", "AI_FALLBACK_USED", event_type, entity_id),
    ])


def test_successful_live_extraction_records_one_run(services):
    client, audit_store = services
    client.converse.return_value = {
        "output": {"message": {"content": [{"text": json.dumps(mock_extraction())}]}},
    }

    status, response = invoke(EXTRACT, EXTRACTION_REQUEST)

    assert status == 200
    assert response["data"]["source"] == "BEDROCK"
    audit_store.transact.assert_called_once_with([
        ("USR-3001", "AI_EXTRACTION_RUN", "AI_EXTRACTION", "USR-3001"),
    ])


def test_successful_live_explanation_returns_bedrock_response(services):
    client, audit_store = services
    text = "MILP allocated 12 of the 20 requested BLANKETS for REQ-0001."
    client.converse.return_value = {
        "output": {"message": {"content": [{"text": json.dumps({"explanation": text})}]}},
    }

    status, response = invoke(EXPLAIN, EXPLANATION_REQUEST)

    assert status == 200
    assert response == {
        "success": True, "message": "Success",
        "data": {"explanation": text, "source": "BEDROCK"},
    }
    audit_store.transact.assert_not_called()
