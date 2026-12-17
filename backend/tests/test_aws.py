"""Core flow against moto, with tables built from infrastructure/template.yaml."""
import boto3
import pytest
import yaml
from moto import mock_aws

from common import config, repo, store
from conftest import ROOT, call, new_request


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_multi_constructor("!", lambda loader, suffix, node: None)


@pytest.fixture
def aws(monkeypatch):
    for key, value in {"AWS_DEFAULT_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "testing",
                       "AWS_SECRET_ACCESS_KEY": "testing", "REPOSITORY_BACKEND": "dynamodb",
                       "JWT_SECRET_PARAM": "/w/jwt", "UPLOADS_BUCKET": "uploads"}.items():
        monkeypatch.setenv(key, value)
    with mock_aws():
        boto3.client("ssm").put_parameter(Name="/w/jwt", Value="s" * 40, Type="SecureString")
        resources = yaml.load((ROOT / "infrastructure/template.yaml").read_text(), _Loader)["Resources"]
        db = boto3.resource("dynamodb")
        for resource in resources.values():
            if resource["Type"] != "AWS::DynamoDB::Table":
                continue
            props = {k: v for k, v in resource["Properties"].items()
                     if k not in ("TableName", "TimeToLiveSpecification")}
            name = [n for n in [*store.KEYS, "counters"] if _key(props) == store.KEYS.get(n, "name")][0]
            monkeypatch.setenv(f"{name.upper()}_TABLE", name)
            db.create_table(TableName=name, **props)
        store.store.cache_clear()
        yield


def _key(props):
    return props["KeySchema"][0]["AttributeName"]


def test_request_flow_on_dynamodb(aws):
    key = "7b0c2a52-7a6e-4a6e-9d4a-2f1f3c1e9a10"
    first = new_request(key=key, image_keys=["evidence/USR-1001/a1.jpg"])
    assert first[0] == 201 and first == new_request(key=key, image_keys=["evidence/USR-1001/a1.jpg"])

    status, body = call("GET", "/requests/REQ-0001", user="USR-3001")
    assert status == 200 and isinstance(body["data"]["location"]["lat"], float)
    assert body["data"]["image_urls"][0].startswith("https://uploads.s3")

    verify = {"decision": "APPROVE", "version": 1}
    assert call("PATCH", "/requests/REQ-0001/verification", verify, user="USR-3001")[0] == 200
    assert [r["request_id"] for r in repo.list_requests_by_status(["APPROVED"])] == ["REQ-0001"]
    assert repo.list_requests_by_status(["PENDING_VERIFICATION"]) == []
    assert len(store.store().scan("audit")) == 2

    with pytest.raises(store.TransactionFailed):
        repo.update_request_tx(repo.get_request("REQ-0001"), 1, "PENDING_VERIFICATION", [])


def test_stock_transactions_on_dynamodb(aws):
    from common.demo_users import DEMO_USERS
    from conftest import approved_request, commit, donate, plan, seed_inventory
    from test_stock import make_delivery

    seed_inventory(blankets=10)
    assert donate(5)[0] == 201
    record = repo.get_inventory("INV-0001")
    assert record["quantity_available"] == 15 and record["version"] == 2

    rid = approved_request(12)
    assert commit(plan((rid, 12)))[0] == 201
    assert repo.get_inventory("INV-0001")["quantity_available"] == 3
    assert repo.get_allocation("ALC-0001")["lines"][0]["priority_score"] == 78.5

    with pytest.raises(store.TransactionFailed) as failure:
        store.store().transact([repo.reserve_inventory("INV-0001", 4)])
    assert failure.value.failed == {0}
    with pytest.raises(store.TransactionFailed):
        store.store().transact([repo.credit_inventory("INV-0099", 1)])  # must not create a record

    make_delivery(rid, 12)
    repo.record_delivery_tx("DEL-0001", DEMO_USERS["USR-4001"], "proof/USR-4001/a.jpg")
    assert repo.get_request(rid)["status"] == "FULFILLED"

    body = {"purpose": "REQUEST_EVIDENCE", "content_type": "image/jpeg", "file_name": "a.jpg"}
    data = call("POST", "/uploads/presign", body, user="USR-1001")[1]["data"]
    assert data["upload_url"].startswith("https://") and "policy" in data["fields"]


def test_full_workflow_on_dynamodb(aws, monkeypatch):
    from test_integration import test_full_workflow

    test_full_workflow(monkeypatch)
