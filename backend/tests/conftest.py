import json
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from common import config, store  # noqa: E402
from common.auth import issue_token  # noqa: E402
from common.demo_users import DEMO_USERS  # noqa: E402
from core.handler import handler  # noqa: E402

CODE = "test-access-code"


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("REPOSITORY_BACKEND", "memory")
    monkeypatch.setenv("JWT_SECRET", "test-only-secret-" * 3)
    monkeypatch.setenv("DEMO_ACCESS_CODE", CODE)
    for name in ("JWT_SECRET_PARAM", "DEMO_ACCESS_CODE_PARAM", "UPLOADS_BUCKET", "ALLOWED_ORIGINS"):
        monkeypatch.delenv(name, raising=False)
    store.store.cache_clear()
    config._ssm_parameter.cache_clear()
    yield
    store.store.cache_clear()
    config._ssm_parameter.cache_clear()


def call(method, path, body=None, user=None, key=None, query=None, token=None, headers=None):
    headers = dict(headers or {})
    if user:
        token = issue_token(DEMO_USERS[user])
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if key:
        headers["Idempotency-Key"] = key
    if body is not None and not isinstance(body, str):
        body = json.dumps(body)
    response = handler({"httpMethod": method, "path": f"/api/v1{path}", "headers": headers,
                        "body": body, "queryStringParameters": query})
    return response["statusCode"], json.loads(response["body"] or "{}")


def example(name):
    return json.loads((ROOT / "contracts/examples" / f"{name}.json").read_text())


def new_request(user="USR-1001", key=None, **changes):
    body = {**example("requests.create.request"), "image_keys": [], **changes}
    return call("POST", "/requests", body, user=user, key=key or str(uuid.uuid4()))


def seed_inventory(blankets=40, food=60):
    from common.depots import DEPOTS

    records = [("INV-0001", "BLANKETS", blankets), ("INV-0007", "FOOD", food)]
    store.store().transact([store.Put("inventory", {
        "inventory_id": i, "resource_type": r, "depot_id": "DEP-0001", **DEPOTS["DEP-0001"],
        "quantity_available": q, "version": 1,
        "created_at": "2026-12-17T00:00:00Z", "updated_at": "2026-12-17T00:00:00Z"}) for i, r, q in records])


def approved_request(quantity=15):
    rid = new_request(items=[{"resource_type": "BLANKETS", "quantity_requested": quantity}])[1]["data"]["request_id"]
    call("PATCH", f"/requests/{rid}/verification", {"decision": "APPROVE", "version": 1}, user="USR-3001")
    return rid


def plan(*lines):
    return {"solver_used": "GREEDY", "fallback_used": False, "lines": [
        {"request_id": rid, "resource_type": "BLANKETS", "inventory_id": "INV-0001", "quantity": q,
         "priority_score": 78.5, "explanation": None} for rid, q in lines]}


def commit(body, key=None):
    return call("POST", "/allocations/commit", body, user="USR-3001", key=key or str(uuid.uuid4()))


def donate(quantity=50, key=None, depot="DEP-0001"):
    body = {"depot_id": depot, "items": [{"resource_type": "BLANKETS", "quantity": quantity}], "note": ""}
    return call("POST", "/donations", body, user="USR-2001", key=key or str(uuid.uuid4()))
