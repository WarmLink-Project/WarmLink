import time

import jwt
import pytest

from common import config
from common.demo_users import DEMO_USERS
from conftest import CODE, call


@pytest.mark.parametrize("account", list(DEMO_USERS))
def test_login_then_me(account):
    status, body = call("POST", "/auth/demo-login", {"account_id": account, "access_code": CODE})
    assert status == 200 and body["data"]["expires_in"] == 7200
    status, me = call("GET", "/auth/me", token=body["data"]["token"])
    assert status == 200 and me["data"]["user"] == DEMO_USERS[account]


@pytest.mark.parametrize("body", [
    {"account_id": "USR-3001", "access_code": "wrong-code"},
    {"account_id": "USR-9999", "access_code": CODE},
])
def test_bad_credentials(body):
    status, payload = call("POST", "/auth/demo-login", body)
    assert status == 401 and payload["error"]["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("body", [None, "nope", "[]", {}, {"account_id": "USR-3001"}])
def test_bad_login_body(body):
    status, payload = call("POST", "/auth/demo-login", body)
    assert status == 400 and payload["error"]["code"] == "VALIDATION_ERROR"


def sign(key=None, algorithm="HS256", **changes):
    now = int(time.time())
    claims = {"sub": "USR-3001", "role": "NGO", "iat": now, "exp": now + 60, **changes}
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, None if algorithm == "none" else key or config.jwt_secret(), algorithm=algorithm)


@pytest.mark.parametrize("token", [
    lambda: None, lambda: "garbage", lambda: sign(exp=1), lambda: sign(key="x" * 48),
    lambda: sign(role="DONOR"), lambda: sign(sub="USR-9999"), lambda: sign(exp=None),
    lambda: sign(algorithm="none"),
])
def test_rejected_tokens(token):
    status, payload = call("GET", "/auth/me", token=token())
    assert status == 401 and payload["error"]["code"] == "UNAUTHENTICATED"


def test_missing_secret_does_not_leak(monkeypatch):
    monkeypatch.setenv("DEMO_ACCESS_CODE", "")
    status, payload = call("POST", "/auth/demo-login", {"account_id": "USR-3001", "access_code": "x"})
    assert status == 500 and payload["error"]["message"] == "Something went wrong"


def test_cors_only_for_allowed_origins():
    from core.handler import handler

    event = {"httpMethod": "OPTIONS", "path": "/api/v1/requests", "headers": {"origin": "http://localhost:5173"}}
    response = handler(event)
    assert response["statusCode"] == 204
    assert response["headers"]["Access-Control-Allow-Origin"] == "http://localhost:5173"
    event["headers"] = {"origin": "https://evil.example"}
    assert "Access-Control-Allow-Origin" not in handler(event)["headers"]
