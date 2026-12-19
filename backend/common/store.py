"""Storage primitives with an in-memory and a DynamoDB implementation. Use common.repo instead."""
import copy
import json
import threading
import time
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from common import config

KEYS = {
    "requests": "request_id", "donations": "donation_id", "inventory": "inventory_id",
    "allocations": "allocation_id", "deliveries": "delivery_id", "audit": "audit_id",
    "idempotency": "idem_key",
}


class TransactionFailed(Exception):
    """A condition in a transaction did not hold; nothing was written.

    failed holds the positions of the operations whose condition failed.
    """

    def __init__(self, failed: set | None = None):
        super().__init__(failed)
        self.failed = failed or set()


@dataclass
class Put:
    table: str
    item: dict
    new: bool = False                    # the key must not exist yet
    expect: dict | None = None           # current attributes must equal these
    expired_before: int | None = None    # with new=True: an expired record may be replaced


@dataclass
class Increment:
    """Atomically change numbers on an existing record."""
    table: str
    key: str
    add: dict                            # attribute -> signed amount
    set: dict | None = None              # attribute -> new value
    at_least: dict | None = None         # attribute -> required current minimum


class MemoryStore:
    def __init__(self):
        self.tables = {name: {} for name in KEYS}
        self.counters = {}
        self._lock = threading.Lock()

    def get(self, table: str, key: str):
        with self._lock:
            return copy.deepcopy(self.tables[table].get(key))

    def scan(self, table: str) -> list:
        with self._lock:
            return copy.deepcopy(list(self.tables[table].values()))

    def query_status(self, table: str, status: str) -> list:
        return [i for i in self.scan(table) if i["status"] == status]

    def next_number(self, name: str) -> int:
        with self._lock:
            self.counters[name] = self.counters.get(name, 0) + 1
            return self.counters[name]

    def _holds(self, op) -> bool:
        if isinstance(op, Increment):
            current = self.tables[op.table].get(op.key)
            return current is not None and all(current[k] >= v for k, v in (op.at_least or {}).items())
        current = self.tables[op.table].get(op.item[KEYS[op.table]])
        if op.new and current is not None:
            if op.expired_before is None or current["expires_at"] >= op.expired_before:
                return False
        if op.expect:
            return current is not None and all(current.get(k) == v for k, v in op.expect.items())
        return True

    def transact(self, operations: list):
        with self._lock:
            failed = {i for i, op in enumerate(operations) if not self._holds(op)}
            if failed:
                raise TransactionFailed(failed)
            for op in operations:
                if isinstance(op, Increment):
                    item = {**self.tables[op.table][op.key], **(op.set or {})}
                    for attribute, amount in op.add.items():
                        item[attribute] += amount
                    self.tables[op.table][op.key] = item
                else:
                    self.tables[op.table][op.item[KEYS[op.table]]] = copy.deepcopy(op.item)


def _to_dynamo(item: dict) -> dict:
    return json.loads(json.dumps(item), parse_float=Decimal)  # DynamoDB rejects floats


def _from_dynamo(value):
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


class DynamoStore:
    def __init__(self):
        import boto3

        self._db = boto3.resource("dynamodb")

    def _table(self, name: str):
        return self._db.Table(config.table_name(name))

    def get(self, table: str, key: str):
        item = self._table(table).get_item(Key={KEYS[table]: key}, ConsistentRead=True).get("Item")
        return _from_dynamo(item) if item else None

    def _pages(self, operation, **kwargs) -> list:
        items = []
        while True:
            page = operation(**kwargs)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                return _from_dynamo(items)
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def scan(self, table: str) -> list:
        return self._pages(self._table(table).scan)

    def query_status(self, table: str, status: str) -> list:
        return self._pages(self._table(table).query, IndexName="status-index",
                           KeyConditionExpression="#s = :s",
                           ExpressionAttributeNames={"#s": "status"},
                           ExpressionAttributeValues={":s": status})

    def next_number(self, name: str) -> int:
        result = self._table("counters").update_item(
            Key={"name": name}, UpdateExpression="ADD #v :one",
            ExpressionAttributeNames={"#v": "value"}, ExpressionAttributeValues={":one": 1},
            ReturnValues="UPDATED_NEW")
        return int(result["Attributes"]["value"])

    def _operation(self, put: Put) -> dict:
        names, values, conditions = {}, {}, []
        if put.new:
            names["#key"] = KEYS[put.table]
            condition = "attribute_not_exists(#key)"
            if put.expired_before is not None:
                names["#exp"], values[":now"] = "expires_at", put.expired_before
                condition = f"({condition} OR #exp < :now)"
            conditions.append(condition)
        for index, (attribute, value) in enumerate((put.expect or {}).items()):
            names[f"#e{index}"], values[f":e{index}"] = attribute, value
            conditions.append(f"#e{index} = :e{index}")
        operation = {"TableName": config.table_name(put.table), "Item": _to_dynamo(put.item)}
        if conditions:
            operation["ConditionExpression"] = " AND ".join(conditions)
            operation["ExpressionAttributeNames"] = names
        if values:
            operation["ExpressionAttributeValues"] = values
        return {"Put": operation}

    def _increment(self, op: Increment) -> dict:
        names, values, assignments = {"#key": KEYS[op.table]}, {}, []
        conditions = ["attribute_exists(#key)"]
        for index, (attribute, amount) in enumerate(op.add.items()):
            names[f"#a{index}"], values[f":a{index}"] = attribute, amount
            assignments.append(f"#a{index} = #a{index} + :a{index}")
        for index, (attribute, value) in enumerate((op.set or {}).items()):
            names[f"#s{index}"], values[f":s{index}"] = attribute, value
            assignments.append(f"#s{index} = :s{index}")
        for index, (attribute, minimum) in enumerate((op.at_least or {}).items()):
            names[f"#m{index}"], values[f":m{index}"] = attribute, minimum
            conditions.append(f"#m{index} >= :m{index}")
        return {"Update": {
            "TableName": config.table_name(op.table), "Key": {KEYS[op.table]: op.key},
            "UpdateExpression": "SET " + ", ".join(assignments),
            "ConditionExpression": " AND ".join(conditions),
            "ExpressionAttributeNames": names, "ExpressionAttributeValues": values}}

    def transact(self, operations: list):
        client = self._db.meta.client
        items = [self._increment(o) if isinstance(o, Increment) else self._operation(o) for o in operations]
        for attempt in range(4):
            try:
                client.transact_write_items(TransactItems=items)
                return
            except client.exceptions.TransactionCanceledException as exc:
                codes = [r.get("Code") for r in exc.response.get("CancellationReasons", [])]
                failed = {i for i, code in enumerate(codes) if code == "ConditionalCheckFailed"}
                if failed:
                    raise TransactionFailed(failed) from None
                if "TransactionConflict" not in codes:
                    raise
                time.sleep(0.05 * 2 ** attempt)  # another write touched the same record
        raise TransactionFailed()


@lru_cache(maxsize=1)
def store():
    return DynamoStore() if config.repository_backend() == "dynamodb" else MemoryStore()
