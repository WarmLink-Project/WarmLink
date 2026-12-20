import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from common import repo
from common.store import store
from conftest import call, example, new_request


def verify(rid="REQ-0001", user="USR-3001", **changes):
    body = {"decision": "APPROVE", "version": 1, "reason": "Field visit", **changes}
    body = {k: v for k, v in body.items() if v is not None}
    return call("PATCH", f"/requests/{rid}/verification", body, user=user)


def test_create():
    status, body = new_request()
    data = body["data"]
    assert status == 201 and data["request_id"] == "REQ-0001"
    assert data["status"] == "PENDING_VERIFICATION" and data["version"] == 1
    assert data["items"][0]["quantity_allocated"] == 0
    assert [a["action"] for a in store().scan("audit")] == ["REQUEST_CREATED"]


def test_ai_output_never_approves():
    ai = {**example("ai.extract.response")["data"]["extraction"], "confidence": 1}
    assert new_request(ai_extraction=ai)[1]["data"]["status"] == "PENDING_VERIFICATION"


@pytest.mark.parametrize("changes", [
    {"description": "short"}, {"beneficiaries": 0}, {"beneficiaries": True}, {"severity": "EXTREME"},
    {"items": []}, {"status": "APPROVED"},
    {"items": [{"resource_type": "FOOD", "quantity_requested": 1}] * 2},
    {"items": [{"resource_type": "FOOD", "quantity_requested": 10001}]},
    {"location": {"lat": 91, "lng": 0, "address": "a", "area_label": "b"}},
    {"image_keys": ["evidence/USR-1002/x.jpg"]}, {"image_keys": ["evidence/USR-1001/../x.jpg"]},
])
def test_create_validation(changes):
    status, body = new_request(**changes)
    assert status == 400 and body["error"]["code"] == "VALIDATION_ERROR"
    assert repo.list_requests() == []


def test_idempotency():
    key = str(uuid.uuid4())
    first, second = new_request(key=key), new_request(key=key)
    assert first == second and first[0] == 201 and len(repo.list_requests()) == 1
    assert new_request(key=key, beneficiaries=99)[0] == 400
    assert new_request(user="USR-1002", key=key)[1]["data"]["request_id"] == "REQ-0002"
    status, body = call("POST", "/requests", example("requests.create.request") | {"image_keys": []}, user="USR-1001")
    assert status == 400 and body["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_concurrent_same_key_creates_once():
    key = str(uuid.uuid4())
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: new_request(key=key), range(8)))
    assert {r[1]["data"]["request_id"] for r in results} == {repo.list_requests()[0]["request_id"]}
    assert len(repo.list_requests()) == 1


def test_list_and_ownership():
    new_request("USR-1001")
    new_request("USR-1002", severity="LOW")
    verify("REQ-0002")
    ids = lambda **kw: [i["request_id"] for i in call("GET", "/requests", **kw)[1]["data"]["items"]]
    assert ids(user="USR-1001") == ["REQ-0001"]
    assert sorted(ids(user="USR-3001")) == ["REQ-0001", "REQ-0002"]
    assert ids(user="USR-3001", query={"status": "APPROVED"}) == ["REQ-0002"]
    assert ids(user="USR-3001", query={"severity": "HIGH"}) == ["REQ-0001"]
    assert len(ids(user="USR-3001", query={"limit": "1"})) == 1
    assert call("GET", "/requests", user="USR-3001", query={"limit": "101"})[0] == 400
    assert call("GET", "/requests/REQ-0002", user="USR-1001")[0] == 403
    assert call("GET", "/requests/REQ-0002", user="USR-3001")[0] == 200
    assert call("GET", "/requests/REQ-0099", user="USR-3001")[0] == 404
    assert call("GET", "/requests/abc", user="USR-3001")[0] == 400


@pytest.mark.parametrize("method,path,user", [
    ("GET", "/requests", "USR-2001"), ("GET", "/requests", "USR-4001"),
    ("POST", "/requests", "USR-3001"), ("PATCH", "/requests/REQ-0001/verification", "USR-1001"),
])
def test_forbidden_roles(method, path, user):
    status, body = call(method, path, user=user)
    assert status == 403 and body["error"]["code"] == "FORBIDDEN"


def test_approve_with_severity_override():
    new_request()
    status, body = verify(severity="CRITICAL")
    data = body["data"]
    assert status == 200 and data["status"] == "APPROVED" and data["severity"] == "CRITICAL"
    assert data["version"] == 2 and data["approved_at"]
    assert verify()[1]["error"]["code"] == "STALE_VERSION"
    assert verify(version=2)[1]["error"]["code"] == "INVALID_STATE"


def test_reject_needs_reason():
    new_request()
    assert verify(decision="REJECT", reason=None)[0] == 400
    assert verify(decision="REJECT", reason="   ")[0] == 400
    status, body = verify(decision="REJECT", reason="Duplicate entry")
    assert status == 200 and body["data"]["status"] == "REJECTED" and body["data"]["approved_at"] is None


def test_concurrent_verification_has_one_winner():
    new_request()
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(r[0] for r in pool.map(lambda _: verify(), range(8)))
    assert codes == [200] + [409] * 7
    assert repo.get_request("REQ-0001")["version"] == 2
