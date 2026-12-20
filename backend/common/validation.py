"""Validate request bodies against the schemas copied from contracts/."""
import base64
import json
import re
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from common.errors import ValidationFailed

SCHEMA_DIR = Path(__file__).parent / "schemas"


def _reject_constant(value):
    raise ValueError(f"{value} is not valid JSON")


def read_json(event: dict):
    try:
        raw = event.get("body") or ""
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw, validate=True).decode()
        return json.loads(raw, parse_constant=_reject_constant)
    except ValueError:
        raise ValidationFailed("Request body must be valid JSON") from None


@lru_cache(maxsize=1)
def _registry() -> Registry:
    schemas = [json.loads(p.read_text()) for p in SCHEMA_DIR.glob("*.schema.json")]
    return Registry().with_resources([(s["$id"], Resource.from_contents(s)) for s in schemas])


def _field(path) -> str:
    text = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in path)
    return text.lstrip(".") or "body"


def validate(data, schema):
    """schema is a dict, or a reference such as "request.schema.json#/$defs/create"."""
    if isinstance(schema, str):
        schema = {"$ref": schema}
    errors = sorted(Draft202012Validator(schema, registry=_registry()).iter_errors(data),
                    key=lambda e: _field(e.absolute_path))
    if errors:
        raise ValidationFailed(details=[
            {"field": _field(e.absolute_path), "issue": e.message[:200]} for e in errors[:5]
        ])
    return data


def parse_body(event: dict, schema):
    return validate(read_json(event), schema)


def check_id(value: str, prefix: str) -> str:
    if not re.fullmatch(prefix + r"-[0-9]{4}", value):
        raise ValidationFailed(f"Invalid {prefix} id")
    return value


def query_params(event: dict) -> dict:
    return event.get("queryStringParameters") or {}


def query_choice(event: dict, name: str, enum):
    value = query_params(event).get(name)
    if value is not None and value not in {e.value for e in enum}:
        raise ValidationFailed(details=[{"field": name, "issue": "unknown value"}])
    return value


def query_limit(event: dict) -> int:
    limit = query_params(event).get("limit", "50")
    if not re.fullmatch(r"[0-9]{1,3}", limit) or not 1 <= int(limit) <= 100:
        raise ValidationFailed(details=[{"field": "limit", "issue": "must be 1 to 100"}])
    return int(limit)


def listing(event: dict, items: list) -> dict:
    items = items[: query_limit(event)]
    return {"items": items, "count": len(items)}
