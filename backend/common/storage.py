"""Private S3 bucket helpers."""
from functools import lru_cache

from common import config

VIEW_SECONDS = 900


@lru_cache(maxsize=1)
def _s3():
    import boto3
    from botocore.config import Config

    return boto3.client("s3", config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def view_url(key: str) -> str:
    """15-minute presigned GET URL. Without a bucket (local mode) returns a placeholder."""
    if not config.uploads_bucket():
        return f"memory://{key}"
    return _s3().generate_presigned_url(
        "get_object", Params={"Bucket": config.uploads_bucket(), "Key": key}, ExpiresIn=VIEW_SECONDS)


UPLOAD_SECONDS = 300
MAX_BYTES = 5 * 1024 * 1024


def upload_post(key: str, content_type: str) -> dict:
    """Presigned POST limited to this key, content type and 1 byte to 5 MB."""
    if not config.uploads_bucket():
        return {"url": "memory://upload", "fields": {"key": key, "Content-Type": content_type}}
    return _s3().generate_presigned_post(
        config.uploads_bucket(), key,
        Fields={"Content-Type": content_type},
        Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, MAX_BYTES]],
        ExpiresIn=UPLOAD_SECONDS)
