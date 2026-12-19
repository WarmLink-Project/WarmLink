"""Environment configuration. Values are read on use, so tests can override them."""
import os
from functools import lru_cache

LOCAL_ORIGIN = "http://localhost:5173"


def repository_backend() -> str:
    return os.getenv("REPOSITORY_BACKEND", "memory")


def table_name(entity: str) -> str:
    """table_name("requests") reads REQUESTS_TABLE."""
    return os.environ[f"{entity.upper()}_TABLE"]


def uploads_bucket() -> str:
    return os.getenv("UPLOADS_BUCKET", "")


def allowed_origins() -> list[str]:
    return [o.strip() for o in os.getenv("ALLOWED_ORIGINS", LOCAL_ORIGIN).split(",") if o.strip()]


@lru_cache(maxsize=8)
def _ssm_parameter(name: str) -> str:
    import boto3

    return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def _secret(name: str, minimum: int) -> str:
    """Read NAME_PARAM from SSM (AWS), otherwise NAME from the environment (local)."""
    param = os.getenv(f"{name}_PARAM")
    value = _ssm_parameter(param) if param else os.getenv(name, "")
    if len(value) < minimum:
        raise RuntimeError(f"{name} is missing or shorter than {minimum} characters")
    return value


def jwt_secret() -> str:
    return _secret("JWT_SECRET", 32)


def demo_access_code() -> str:
    return _secret("DEMO_ACCESS_CODE", 8)
