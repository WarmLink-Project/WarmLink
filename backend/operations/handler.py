"""Lambda entry point of the Operations Lambda (deliveries, analytics, map).

Template Handler path (Backend): `operations.handler.handler`.

One function, `handler(event, context=None)`, routes an API Gateway proxy event to the existing endpoint functions.
It contains no business logic: authentication, role checks, validation and the section 7.1 envelopes stay in
`deliveries_handler`, `analytics_handler`, `map_handler` and `http_utils`.

Supported event formats
  * REST API (payload v1): `httpMethod` + `path`. The architecture (section 16.2) specifies a REST API under /api/v1.
  * HTTP API (payload v2): `requestContext.http.method` + `rawPath`.
The path is matched from `/api/v1` onwards, so a stage prefix such as `/dev/api/v1/...` is fine.

An unknown path, or a known path with a method it does not offer, returns the standard `NOT_FOUND` envelope (404).
The contract has no 405 code, so none is invented.
"""
from __future__ import annotations

import base64
import re
from typing import Any, Callable, Optional

from operations import analytics_handler, deliveries_handler, map_handler
from operations.deps import Deps, default_deps

NOT_FOUND = "NOT_FOUND"
API_PREFIX = "/api/v1"
_ID = r"(?P<id>[^/]+)"

# (HTTP method, path regex, endpoint function). Looked up by attribute at call time, so they can be patched in tests.
ROUTES: list[tuple[str, "re.Pattern[str]", str, str]] = [
    ("POST", re.compile(r"^/deliveries$"), "deliveries_handler", "create_delivery"),
    ("GET", re.compile(r"^/deliveries$"), "deliveries_handler", "list_deliveries"),
    ("GET", re.compile(rf"^/deliveries/{_ID}$"), "deliveries_handler", "get_delivery"),
    ("PATCH", re.compile(rf"^/deliveries/{_ID}/status$"), "deliveries_handler", "update_delivery_status"),
    ("GET", re.compile(r"^/analytics/summary$"), "analytics_handler", "get_summary"),
    ("GET", re.compile(r"^/analytics/resources$"), "analytics_handler", "get_resources"),
    ("GET", re.compile(r"^/map/markers$"), "map_handler", "get_markers"),
]
_MODULES = {"deliveries_handler": deliveries_handler, "analytics_handler": analytics_handler, "map_handler": map_handler}


def request_method(event: dict) -> str:
    """HTTP method from a REST (v1) or HTTP API (v2) event, upper-case."""
    method = event.get("httpMethod") or ((event.get("requestContext") or {}).get("http") or {}).get("method") or ""
    return str(method).upper()


def request_path(event: dict) -> Optional[str]:
    """Path below `/api/v1` (for example `/deliveries/DEL-0001`), or None when the event is not under the API prefix."""
    raw = event.get("rawPath") or event.get("path") or ""
    at = str(raw).find(API_PREFIX + "/")
    if at < 0:
        return None
    path = str(raw)[at + len(API_PREFIX):].split("?", 1)[0]
    return path.rstrip("/") or "/"


def resolve(method: str, path: Optional[str]) -> Optional[tuple[Callable, dict]]:
    """(endpoint function, path parameters) for the request, or None."""
    if path is None:
        return None
    for route_method, pattern, module_name, func_name in ROUTES:
        match = pattern.match(path)
        if match and route_method == method:
            return getattr(_MODULES[module_name], func_name), match.groupdict()
    return None


def _prepare_event(event: dict, path_params: dict) -> dict:
    """Copy of the event with the path parameters the endpoint functions read, and a decoded body."""
    prepared = dict(event)
    if path_params:
        prepared["pathParameters"] = {**path_params, **(event.get("pathParameters") or {})}   # API Gateway's own win
    if prepared.get("isBase64Encoded") and isinstance(prepared.get("body"), str):
        prepared["body"] = base64.b64decode(prepared["body"]).decode("utf-8", "replace")
        prepared["isBase64Encoded"] = False
    return prepared


def handler(event: dict, context: Any = None, deps: Deps | None = None):
    """Lambda entry point. `deps` is for tests; Lambda calls `handler(event, context)` and gets `default_deps()`."""
    deps = deps or default_deps()
    method, path = request_method(event), request_path(event)
    target = resolve(method, path)
    if target is None:
        shown = f"{method} {path if path is not None else event.get('rawPath') or event.get('path') or ''}".strip()
        return deps.error(NOT_FOUND, f"No route for {shown}.")
    func, path_params = target
    return func(_prepare_event(event, path_params), context, deps=deps)
