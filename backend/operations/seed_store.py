"""Writers for the demo dataset. Owner: Maps-Ops.

`seed(dataset, store, reset)` is the whole seeding algorithm; stores only implement four operations:
    put_if_absent(table, item) -> bool     (True if written, False if it already existed)
    wipe(table) -> int                     (rows deleted)
    ensure_counter(prefix, minimum)        (counter becomes at least `minimum`, never lowered)
    describe() -> str                      (where this store writes, for the CLI banner)

Table names come from environment variables (REQUESTS_TABLE, DONATIONS_TABLE, INVENTORY_TABLE, ALLOCATIONS_TABLE,
DELIVERIES_TABLE, AUDIT_TABLE, IDEMPOTENCY_TABLE, COUNTERS_TABLE); nothing is hard-coded (section 6.4).
"""
from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Callable, Mapping, Optional

from operations.demo_data import TABLES, Dataset

# Partition key per logical table (section 6.4). Counters use `name`; the value attribute is Backend's choice:
# ASSUMPTION: `value`. Confirm with Backend and change COUNTER_VALUE_ATTR if different.
KEY_ATTR = {
    "requests": "request_id", "donations": "donation_id", "inventory": "inventory_id", "allocations": "allocation_id",
    "deliveries": "delivery_id", "audit": "audit_id", "idempotency": "idem_key", "counters": "name",
}
COUNTER_VALUE_ATTR = "value"
TABLE_ENV = {t: f"{t.upper()}_TABLE" for t in TABLES}


class SeedError(Exception):
    """A refusal or misconfiguration the CLI should report without a stack trace."""


def to_dynamo(value):
    """DynamoDB rejects Python floats; convert every float to Decimal (via its JSON text, so 28.6315 stays 28.6315)."""
    return json.loads(json.dumps(value), parse_float=Decimal)


def table_names_from_env(env: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    env = os.environ if env is None else env
    missing = [var for var in TABLE_ENV.values() if not env.get(var)]
    if missing:
        raise SeedError("Set these environment variables to the table names: " + ", ".join(missing))
    return {t: env[var] for t, var in TABLE_ENV.items()}


class MemoryStore:
    """Dictionary-backed store for tests and --dry-run."""

    def __init__(self):
        self.data: dict[str, dict] = {t: {} for t in TABLES}

    def describe(self) -> str:
        return "in-memory store (nothing is written anywhere)"

    def put_if_absent(self, table: str, item: dict) -> bool:
        key = item[KEY_ATTR[table]]
        if key in self.data[table]:
            return False
        self.data[table][key] = json.loads(json.dumps(item))
        return True

    def wipe(self, table: str) -> int:
        n = len(self.data[table])
        self.data[table].clear()
        return n

    def ensure_counter(self, prefix: str, minimum: int) -> None:
        row = self.data["counters"].setdefault(prefix, {"name": prefix, COUNTER_VALUE_ATTR: 0})
        row[COUNTER_VALUE_ATTR] = max(row[COUNTER_VALUE_ATTR], minimum)

    def count(self, table: str) -> int:
        return len(self.data[table])


def _error_code(exc: Exception) -> str:
    return getattr(exc, "response", {}).get("Error", {}).get("Code", "")


class DynamoStore:
    """boto3 DynamoDB resource backed store. `resource` is injectable so tests can pass a fake."""

    def __init__(self, resource, names: Mapping[str, str]):
        self.resource, self.names = resource, dict(names)
        self.tables = {t: resource.Table(n) for t, n in self.names.items()}

    def describe(self) -> str:
        return "DynamoDB tables: " + ", ".join(f"{t}={n}" for t, n in self.names.items())

    def put_if_absent(self, table: str, item: dict) -> bool:
        try:
            self.tables[table].put_item(
                Item=to_dynamo(item),
                ConditionExpression="attribute_not_exists(#k)",
                ExpressionAttributeNames={"#k": KEY_ATTR[table]},
            )
            return True
        except Exception as exc:  # botocore ClientError, matched by code so boto3 stays optional
            if _error_code(exc) == "ConditionalCheckFailedException":
                return False
            raise

    def wipe(self, table: str) -> int:
        key = KEY_ATTR[table]
        tbl, deleted, start = self.tables[table], 0, None
        while True:
            kwargs = {"ProjectionExpression": "#k", "ExpressionAttributeNames": {"#k": key}}
            if start:
                kwargs["ExclusiveStartKey"] = start
            page = tbl.scan(**kwargs)
            with tbl.batch_writer() as batch:
                for row in page.get("Items", []):
                    batch.delete_item(Key={key: row[key]})
                    deleted += 1
            start = page.get("LastEvaluatedKey")
            if not start:
                return deleted

    def ensure_counter(self, prefix: str, minimum: int) -> None:
        try:
            self.tables["counters"].update_item(
                Key={"name": prefix},
                UpdateExpression="SET #v = :m",
                ConditionExpression="attribute_not_exists(#v) OR #v < :m",
                ExpressionAttributeNames={"#v": COUNTER_VALUE_ATTR},
                ExpressionAttributeValues={":m": minimum},
            )
        except Exception as exc:
            if _error_code(exc) != "ConditionalCheckFailedException":   # already high enough: fine
                raise


def connect(env: Optional[Mapping[str, str]] = None) -> DynamoStore:
    """Real DynamoDB store from environment variables. boto3 is imported here only."""
    env = os.environ if env is None else env
    names = table_names_from_env(env)
    import boto3  # lazy: tests and --dry-run do not need it
    region = env.get("AWS_REGION") or env.get("AWS_DEFAULT_REGION")
    return DynamoStore(boto3.resource("dynamodb", region_name=region), names)


def guard_reset(names: Mapping[str, str], confirmed: bool) -> None:
    """--reset deletes data, so it needs --yes and refuses anything that looks like production."""
    if not confirmed:
        raise SeedError("--reset deletes every row in the WarmLink tables. Re-run with --yes to confirm.")
    prod = [n for n in names.values() if "prod" in n.lower()]
    if prod:
        raise SeedError("Refusing to reset tables whose names contain 'prod': " + ", ".join(prod))


def seed(dataset: Dataset, store, reset: bool = False, log: Callable[[str], None] = lambda _msg: None) -> dict:
    """Idempotent: without reset, existing rows are left untouched (never overwritten) and counters only go up."""
    report: dict = {"wiped": {}, "written": {}, "skipped": {}, "counters": dict(dataset.counters)}
    if reset:
        for table in TABLES:
            report["wiped"][table] = store.wipe(table)
            log(f"wiped {table}: {report['wiped'][table]} rows")
    for table in TABLES:
        items = dataset.tables.get(table, [])
        if not items:
            continue
        written = sum(1 for item in items if store.put_if_absent(table, item))
        report["written"][table], report["skipped"][table] = written, len(items) - written
        log(f"{table}: {written} written, {len(items) - written} already present")
    for prefix, value in dataset.counters.items():
        store.ensure_counter(prefix, value)
    return report
