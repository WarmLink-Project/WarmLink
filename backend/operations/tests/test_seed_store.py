import json
from decimal import Decimal
from datetime import datetime

import pytest

from operations import seed_store as ss
from operations.demo_data import TABLES, build_dataset

NOW = datetime(2026, 12, 18, 12, 0, 0)


# ------------------------------------------------------------------ seed() with the memory store

class TestSeedAlgorithm:
    def test_first_run_writes_everything(self):
        store = ss.MemoryStore()
        report = ss.seed(build_dataset(NOW), store)
        assert report["written"] == {"requests": 8, "inventory": 9} and report["skipped"] == {"requests": 0, "inventory": 0}
        assert store.count("requests") == 8 and store.count("inventory") == 9
        assert {k: v["value"] for k, v in store.data["counters"].items()} == {"REQ": 8, "INV": 9, "DEP": 3}

    def test_second_run_is_a_no_op(self):
        store = ss.MemoryStore()
        ss.seed(build_dataset(NOW), store)
        before = json.dumps(store.data, sort_keys=True)
        report = ss.seed(build_dataset(NOW), store)
        assert report["written"] == {"requests": 0, "inventory": 0} and report["skipped"] == {"requests": 8, "inventory": 9}
        assert json.dumps(store.data, sort_keys=True) == before

    def test_rerun_never_overwrites_live_changes(self):
        store = ss.MemoryStore()
        ss.seed(build_dataset(NOW), store)
        store.data["requests"]["REQ-0001"]["status"] = "ALLOCATED"          # the demo moved on
        store.data["inventory"]["INV-0001"]["quantity_available"] = 5
        ss.seed(build_dataset(datetime(2027, 1, 1)), store)                 # later run, different timestamps
        assert store.data["requests"]["REQ-0001"]["status"] == "ALLOCATED"
        assert store.data["inventory"]["INV-0001"]["quantity_available"] == 5

    def test_counters_never_go_down(self):
        store = ss.MemoryStore()
        store.ensure_counter("REQ", 20)                                     # real requests already created
        ss.seed(build_dataset(NOW), store)
        assert store.data["counters"]["REQ"]["value"] == 20

    def test_reset_wipes_then_reseeds(self):
        store = ss.MemoryStore()
        ss.seed(build_dataset(NOW, True), store)
        store.data["idempotency"]["USR-3001#k"] = {"idem_key": "USR-3001#k"}
        store.data["requests"]["REQ-0099"] = {"request_id": "REQ-0099"}
        report = ss.seed(build_dataset(NOW), store, reset=True)
        assert report["wiped"]["requests"] == 9 and report["wiped"]["idempotency"] == 1 and set(report["wiped"]) == set(TABLES)
        assert store.count("requests") == 8 and store.count("deliveries") == 0 and store.count("idempotency") == 0
        assert "REQ-0099" not in store.data["requests"]

    def test_reset_can_change_profile(self):
        store = ss.MemoryStore()
        ss.seed(build_dataset(NOW), store)
        ss.seed(build_dataset(NOW, True), store, reset=True)
        assert store.count("deliveries") == 7 and store.count("allocations") == 1
        ss.seed(build_dataset(NOW), store, reset=True)
        assert store.count("deliveries") == 0

    def test_log_callback(self):
        lines = []
        ss.seed(build_dataset(NOW), ss.MemoryStore(), log=lines.append)
        assert any(l.startswith("requests: 8 written") for l in lines)


# ------------------------------------------------------------------ guards and configuration

class TestGuards:
    NAMES = {t: f"warmlink-dev-{t}" for t in TABLES}

    def test_reset_needs_confirmation(self):
        with pytest.raises(ss.SeedError, match="--yes"):
            ss.guard_reset(self.NAMES, confirmed=False)
        ss.guard_reset(self.NAMES, confirmed=True)

    def test_reset_refuses_prod_names(self):
        with pytest.raises(ss.SeedError, match="prod"):
            ss.guard_reset({**self.NAMES, "requests": "warmlink-PROD-requests"}, confirmed=True)

    def test_table_names_from_env(self):
        env = {f"{t.upper()}_TABLE": f"x-{t}" for t in TABLES}
        assert ss.table_names_from_env(env) == {t: f"x-{t}" for t in TABLES}

    def test_missing_env_lists_the_variables(self):
        with pytest.raises(ss.SeedError) as exc:
            ss.table_names_from_env({"REQUESTS_TABLE": "x"})
        assert "DONATIONS_TABLE" in str(exc.value) and "REQUESTS_TABLE" not in str(exc.value)


def test_to_dynamo_has_no_floats():
    out = ss.to_dynamo({"lat": 28.6315, "n": 3, "nested": [{"s": 0.9}], "none": None, "t": True})
    assert out["lat"] == Decimal("28.6315") and isinstance(out["n"], int) and out["nested"][0]["s"] == Decimal("0.9")
    assert out["none"] is None and out["t"] is True

    def walk(v):
        assert not isinstance(v, float)
        if isinstance(v, dict):
            [walk(x) for x in v.values()]
        if isinstance(v, list):
            [walk(x) for x in v]
    walk(ss.to_dynamo(build_dataset(NOW, True).tables))


# ------------------------------------------------------------------ DynamoStore against a fake boto3 resource

class FakeClientError(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


class FakeBatch:
    def __init__(self, table): self.table = table
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def delete_item(self, Key): self.table.rows.pop(next(iter(Key.values())), None)


class FakeTable:
    def __init__(self, name, key):
        self.name, self.key, self.rows, self.calls = name, key, {}, []

    def put_item(self, Item, ConditionExpression=None, ExpressionAttributeNames=None):
        self.calls.append(("put", ConditionExpression, ExpressionAttributeNames))
        k = Item[self.key]
        if ConditionExpression and k in self.rows:
            raise FakeClientError("ConditionalCheckFailedException")
        self.rows[k] = Item

    def scan(self, ProjectionExpression=None, ExpressionAttributeNames=None, ExclusiveStartKey=None):
        """Pages of 2 keys in key order; continues strictly after ExclusiveStartKey, like DynamoDB."""
        after = ExclusiveStartKey[self.key] if ExclusiveStartKey else None
        keys = [k for k in sorted(self.rows) if after is None or k > after]
        page = keys[:2]
        out = {"Items": [{self.key: k} for k in page]}
        if len(keys) > 2:
            out["LastEvaluatedKey"] = {self.key: page[-1]}
        return out

    def batch_writer(self): return FakeBatch(self)

    def update_item(self, Key, UpdateExpression, ConditionExpression, ExpressionAttributeNames, ExpressionAttributeValues):
        row = self.rows.setdefault(Key["name"], {"name": Key["name"]})
        cur, new = row.get("value"), ExpressionAttributeValues[":m"]
        if cur is not None and cur >= new:
            raise FakeClientError("ConditionalCheckFailedException")
        row["value"] = new


class FakeResource:
    def __init__(self):
        self.tables = {name: FakeTable(name, ss.KEY_ATTR[t]) for t, name in
                       {t: f"warmlink-dev-{t}" for t in TABLES}.items()}

    def Table(self, name): return self.tables[name]


@pytest.fixture
def dynamo():
    resource = FakeResource()
    return ss.DynamoStore(resource, {t: f"warmlink-dev-{t}" for t in TABLES}), resource


class TestDynamoStore:
    def test_put_if_absent_uses_a_condition_on_the_key(self, dynamo):
        store, res = dynamo
        assert store.put_if_absent("requests", {"request_id": "REQ-0001", "lat": 28.5}) is True
        assert store.put_if_absent("requests", {"request_id": "REQ-0001", "lat": 99.9}) is False
        table = res.Table("warmlink-dev-requests")
        assert table.calls[0][1:] == ("attribute_not_exists(#k)", {"#k": "request_id"})
        assert table.rows["REQ-0001"]["lat"] == Decimal("28.5")             # first write kept, floats converted

    def test_other_errors_are_not_swallowed(self, dynamo):
        store, res = dynamo
        def boom(**kw): raise FakeClientError("ProvisionedThroughputExceededException")
        res.Table("warmlink-dev-requests").put_item = boom
        with pytest.raises(FakeClientError):
            store.put_if_absent("requests", {"request_id": "REQ-0001"})

    def test_wipe_paginates(self, dynamo):
        store, res = dynamo
        for n in range(1, 6):
            store.put_if_absent("inventory", {"inventory_id": f"INV-000{n}"})
        assert store.wipe("inventory") == 5 and res.Table("warmlink-dev-inventory").rows == {}

    def test_counter_only_goes_up(self, dynamo):
        store, res = dynamo
        store.ensure_counter("REQ", 8)
        store.ensure_counter("REQ", 3)
        assert res.Table("warmlink-dev-counters").rows["REQ"]["value"] == 8
        store.ensure_counter("REQ", 12)
        assert res.Table("warmlink-dev-counters").rows["REQ"]["value"] == 12

    def test_full_seed_through_dynamo_store_is_idempotent(self, dynamo):
        store, res = dynamo
        ss.seed(build_dataset(NOW, True), store)
        counts = {t: len(res.Table(f"warmlink-dev-{t}").rows) for t in TABLES}
        assert counts["requests"] == 8 and counts["deliveries"] == 7 and counts["counters"] == 7
        report = ss.seed(build_dataset(NOW, True), store)
        assert sum(report["written"].values()) == 0
        assert {t: len(res.Table(f"warmlink-dev-{t}").rows) for t in TABLES} == counts
