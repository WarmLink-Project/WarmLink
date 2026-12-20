"""The common response envelope."""
import json


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(body),
    }


def success(data=None, message: str = "Success", status: int = 200) -> dict:
    return _response(status, {"success": True, "data": {} if data is None else data, "message": message})


def failure(status: int, code: str, message: str, details: list | None = None) -> dict:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return _response(status, {"success": False, "error": error})
