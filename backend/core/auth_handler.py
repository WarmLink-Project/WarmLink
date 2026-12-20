import hmac

from common import config
from common.auth import EXPIRY_SECONDS, issue_token, require_roles
from common.demo_users import DEMO_USERS
from common.errors import Unauthenticated
from common.responses import success
from common.validation import parse_body

LOGIN_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["account_id", "access_code"],
    "properties": {"account_id": {"type": "string", "maxLength": 20},
                   "access_code": {"type": "string", "maxLength": 200}},
}


def demo_login(event):
    body = parse_body(event, LOGIN_SCHEMA)
    user = DEMO_USERS.get(body["account_id"])
    code_ok = hmac.compare_digest(body["access_code"].encode(), config.demo_access_code().encode())
    if user is None or not code_ok:
        raise Unauthenticated("Invalid account or access code")
    return success({"token": issue_token(user), "expires_in": EXPIRY_SECONDS, "user": user}, "Signed in")


@require_roles()
def me(event, user):
    return success({"user": user})


ROUTES = {
    "POST /api/v1/auth/demo-login": demo_login,
    "GET /api/v1/auth/me": me,
}
