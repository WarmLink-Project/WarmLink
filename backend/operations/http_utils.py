"""Small helpers shared by deliveries_handler, analytics_handler and map_handler (Lambda proxy plumbing)."""
from __future__ import annotations

import functools
import json
from typing import Any, Callable

from operations.delivery_rules import FORBIDDEN, VALIDATION_ERROR, RuleError
from operations.deps import Deps, default_deps


def endpoint(fn: Callable) -> Callable:
    """Wraps `fn(event, caller, deps)` as a Lambda handler `(event, context=None, deps=None)`.

    Resolves deps and the caller, and turns RuleError into the section 7.1 error envelope.
    Unexpected exceptions are left for Backend's error wrapper (INTERNAL_ERROR).
    """
    @functools.wraps(fn)
    def wrapper(event: dict, context: Any = None, deps: Deps | None = None):
        deps = deps or default_deps()
        try:
            caller = deps.get_caller(event)
            return fn(event, caller, deps)
        except RuleError as err:
            return deps.error(err.code, err.message, err.details)
    return wrapper


def require_role(caller: dict, *roles: str) -> None:
    if caller.get("role") not in roles:
        raise RuleError(FORBIDDEN, "Your role is not allowed to do this.")


def headers(event: dict) -> dict:
    return event.get("headers") or {}


def json_body(event: dict) -> Any:
    raw = event.get("body")
    if raw is None or raw == "":
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        raise RuleError(VALIDATION_ERROR, "Request body is not valid JSON.") from None
