"""Idempotency-Key support for the four create endpoints (decision D6)."""
import hashlib
import json
import time
import uuid

from common.errors import AlreadyExists, AppError, IdempotencyKeyRequired, ValidationFailed
from common.responses import success
from common.store import Put, TransactionFailed, store

TTL_SECONDS = 24 * 3600


def _key(event: dict) -> str:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    value = headers.get("idempotency-key")
    if not value:
        raise IdempotencyKeyRequired()
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise ValidationFailed("Idempotency-Key must be a UUID") from None


def create(event: dict, user: dict, body: dict, build, on_failure=None) -> dict:
    """Run a create operation once per key.

    build() returns (data, message, puts). The puts and the stored response are
    written in one transaction. Returns the 201 response. on_failure(exc) may return
    the AppError to raise when a condition in the transaction fails.
    """
    idem_key = f"{user['user_id']}#{_key(event)}"
    route = f"{event.get('httpMethod')} {event.get('path')}"
    fingerprint = hashlib.sha256((route + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def replay():
        saved = store().get("idempotency", idem_key)
        if not saved or saved["expires_at"] < time.time():
            return None
        if saved["fingerprint"] != fingerprint:
            raise ValidationFailed("Idempotency-Key was already used with a different request")
        response = json.loads(saved["response"])
        return success(response["data"], response["message"], 201)

    if previous := replay():
        return previous
    try:
        data, message, puts = build()
    except AppError:
        if previous := replay():  # the same key finished while we were checking
            return previous
        raise
    record = Put("idempotency", {
        "idem_key": idem_key, "fingerprint": fingerprint,
        "response": json.dumps({"data": data, "message": message}),
        "expires_at": int(time.time()) + TTL_SECONDS,
    }, new=True, expired_before=int(time.time()))
    try:
        store().transact([*puts, record])
    except TransactionFailed as exc:
        if previous := replay():  # a concurrent call with the same key won
            return previous
        raise (on_failure(exc) if on_failure else AlreadyExists()) from None
    return success(data, message, 201)
