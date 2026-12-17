"""Routing, CORS, logging and error handling for API Gateway REST API events."""
import json
import logging
import re

from common import config
from common.errors import AppError, NotFound
from common.responses import failure

logger = logging.getLogger("warmlink")
logger.setLevel(logging.INFO)


def _compile(route: str):
    method, path = route.split(" ", 1)
    return method, re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$")


def _cors(event: dict) -> dict:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    origin = headers.get("origin")
    if origin not in config.allowed_origins():
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Idempotency-Key",
        "Access-Control-Allow-Methods": "GET, POST, PATCH, OPTIONS",
        "Vary": "Origin",
    }


def router(routes: dict):
    """Build a Lambda handler from {"GET /api/v1/things/{id}": function(event)}.

    Path values are passed in event["path_params"].
    """
    table = [(*_compile(route), func) for route, func in routes.items()]

    def dispatch(event):
        method, path = event.get("httpMethod"), (event.get("path") or "").rstrip("/")
        for route_method, pattern, func in table:
            match = pattern.match(path)
            if match and route_method == method:
                event["path_params"] = match.groupdict()
                event["pathParameters"] = match.groupdict()  # same shape API Gateway uses
                return func(event)
        raise NotFound("Route not found")

    def handler(event, context=None):
        if event.get("httpMethod") == "OPTIONS":
            return {"statusCode": 204, "headers": _cors(event), "body": ""}
        try:
            response = dispatch(event)
        except AppError as exc:
            response = failure(exc.status, exc.code, exc.message, exc.details)
        except Exception:
            logger.exception("Unhandled error on %s %s", event.get("httpMethod"), event.get("path"))
            response = failure(500, "INTERNAL_ERROR", "Something went wrong")
        response["headers"].update(_cors(event))
        # No tokens, bodies or image content in logs.
        logger.info(json.dumps({
            "request_id": (event.get("requestContext") or {}).get("requestId"),
            "user_id": event.get("user_id"),
            "method": event.get("httpMethod"),
            "path": event.get("path"),
            "status": response["statusCode"],
        }))
        return response

    return handler
