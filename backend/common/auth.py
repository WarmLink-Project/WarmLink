"""JWT issue/verify and role checks."""
import time
from functools import wraps

import jwt

from common import config
from common.demo_users import DEMO_USERS
from common.errors import Forbidden, Unauthenticated

ALGORITHM = "HS256"
EXPIRY_SECONDS = 7200


def issue_token(user: dict) -> str:
    now = int(time.time())
    claims = {"sub": user["user_id"], "role": user["role"], "iat": now, "exp": now + EXPIRY_SECONDS}
    return jwt.encode(claims, config.jwt_secret(), algorithm=ALGORITHM)


def authenticate(event: dict) -> dict:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    scheme, _, token = (headers.get("authorization") or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthenticated("Missing bearer token")
    secret = config.jwt_secret()
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM],
                            options={"require": ["sub", "role", "iat", "exp"]})
    except jwt.ExpiredSignatureError:
        raise Unauthenticated("Token has expired") from None
    except jwt.InvalidTokenError:
        raise Unauthenticated("Invalid token") from None
    user = DEMO_USERS.get(claims["sub"])
    if user is None or user["role"] != claims["role"]:
        raise Unauthenticated("Unknown user")
    return user


def require_roles(*roles):
    """Decorator for route functions, which receive (event, user). No roles means any signed-in user."""

    def decorate(func):
        @wraps(func)
        def wrapper(event):
            user = authenticate(event)
            event["user_id"] = user["user_id"]
            if roles and user["role"] not in roles:
                raise Forbidden()
            return func(event, user)

        return wrapper

    return decorate
