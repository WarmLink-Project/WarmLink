import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from common import repo
from common.demo_users import DEMO_USERS
from common.errors import InvalidTransition
from common.store import store
from conftest import approved_request, call, commit, donate, plan, seed_inventory


def stock():
    return repo.get_inventory("INV-0001")["quantity_available"]


def test_donation_credits_stock_once():
    seed_inventory()
    key = str(uuid.uuid4())
    first = donate(50, key)
    assert first == donate(50, key) and first[0] == 201 and first[1]["data"]["status"] == "RECEIVED"
    assert stock() == 90
    assert donate(depot="DEP-0009")[0] == 404
    assert donate(0)[0] == 400
    assert call("GET", "/donations", user="USR-2001")[1]["data"]["count"] == 1
    assert call("GET", "/donations", user="USR-1001")[0] == 403


def test_parallel_donations_all_count():
    seed_inventory()
    with ThreadPoolExecutor(8) as pool:
        assert {r[0] for r in pool.map(lambda _: donate(1), range(8))} == {201}
    assert stock() == 48


def test_inventory_reads():
    seed_inventory()
    data = call("GET", "/inventory", user="USR-2001")[1]["data"]
    assert data["count"] == 2 and data["totals"] == {"BLANKETS": 40, "WINTER_CLOTHES": 0, "FOOD": 60}
    assert call("GET", "/inventory/INV-0001", user="USR-3001")[1]["data"]["quantity_available"] == 40
    assert call("GET", "/inventory/INV-0099", user="USR-3001")[0] == 404
    assert call("GET", "/inventory", user="USR-4001")[0] == 403


def test_commit_full_and_partial():
    seed_inventory()
    a, b = approved_request(15), approved_request(20)
    status, body = commit(plan((a, 15), (b, 12)))
    assert status == 201 and body["data"]["status"] == "COMMITTED"
    assert body["data"]["lines"][0]["depot_id"] == "DEP-0001"
    assert stock() == 13
    assert repo.get_request(a)["status"] == "ALLOCATED"
    assert repo.get_request(b)["status"] == "PARTIALLY_FULFILLED"
    assert call("GET", "/allocations/ALC-0001", user="USR-3001")[0] == 200
    assert commit(plan((b, 8)))[0] == 201 and repo.get_request(b)["status"] == "ALLOCATED"


def test_commit_repeat():
    seed_inventory()
    rid, key = approved_request(15), str(uuid.uuid4())
    first = commit(plan((rid, 15)), key)
    assert first == commit(plan((rid, 15)), key) and stock() == 25
    status, body = commit(plan((rid, 15)))
    assert status == 409 and body["error"]["code"] == "INVALID_STATE" and stock() == 25


@pytest.mark.parametrize("lines,code", [
    ([("REQ-0001", 16)], "INVALID_STATE"),
    ([("REQ-0001", 8), ("REQ-0001", 8)], "INVALID_STATE"),
    ([("REQ-0001", 11)], "INSUFFICIENT_INVENTORY"),
    ([("REQ-0099", 1)], "NOT_FOUND"),
])
def test_commit_rejects_and_writes_nothing(lines, code):
    seed_inventory(blankets=10)
    approved_request(15)
    assert commit(plan(*lines))[1]["error"]["code"] == code
    assert stock() == 10 and repo.list_allocations() == []


def test_commit_needs_approved_request():
    seed_inventory()
    from conftest import new_request

    new_request()
    assert commit(plan(("REQ-0001", 1)))[1]["error"]["code"] == "INVALID_STATE"


def test_competing_commits_never_go_negative(monkeypatch):
    from threading import Barrier

    seed_inventory(blankets=10)
    first, second = approved_request(10), approved_request(10)
    # Hold both commits after they read the stock, so both pass the early check.
    barrier, read = Barrier(2), repo.get_inventory

    def read_then_wait(inventory_id):
        record = read(inventory_id)
        barrier.wait(timeout=5)
        return record

    monkeypatch.setattr(repo, "get_inventory", read_then_wait)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda r: commit(plan((r, 10))), [first, second]))
    monkeypatch.undo()
    assert sorted(r[0] for r in results) == [201, 409]
    assert [r[1]["error"]["code"] for r in results if r[0] == 409] == ["INSUFFICIENT_INVENTORY"]
    assert store().get("inventory", "INV-0001")["quantity_available"] == 0


def make_delivery(rid, quantity, delivery_id="DEL-0001"):
    delivery = {"delivery_id": delivery_id, "allocation_id": "ALC-0001", "request_id": rid, "depot_id": "DEP-0001",
                "volunteer_id": "USR-4001", "items": [{"resource_type": "BLANKETS", "quantity": quantity}],
                "status": "IN_TRANSIT", "status_history": [], "proof": None, "notes": "",
                "created_at": "2026-12-18T00:00:00Z"}
    store().transact([repo.new_delivery_put(delivery), repo.delivery_lock_put(delivery)])
    return delivery


def test_delivery_completion_fulfils_request():
    seed_inventory()
    rid = approved_request(15)
    commit(plan((rid, 15)))
    make_delivery(rid, 15)
    actor = DEMO_USERS["USR-4001"]
    done = repo.record_delivery_tx("DEL-0001", actor, "proof/USR-4001/a.jpg")
    assert done["status"] == "DELIVERED" and done["proof"]["s3_key"].startswith("proof/")
    request = repo.get_request(rid)
    assert request["status"] == "FULFILLED" and request["items"][0]["quantity_delivered"] == 15
    with pytest.raises(InvalidTransition):
        repo.record_delivery_tx("DEL-0001", actor, "proof/USR-4001/a.jpg")
    with pytest.raises(Exception):
        make_delivery(rid, 15, "DEL-0002")  # same allocation, request and depot


def test_presign():
    body = {"purpose": "REQUEST_EVIDENCE", "content_type": "image/png", "file_name": "../x.exe"}
    status, payload = call("POST", "/uploads/presign", body, user="USR-1001")
    key = payload["data"]["s3_key"]
    assert status == 200 and key.startswith("evidence/USR-1001/") and key.endswith(".png")
    assert call("POST", "/uploads/presign", body, user="USR-4001")[0] == 403
    assert call("POST", "/uploads/presign", body | {"content_type": "text/html"}, user="USR-1001")[0] == 400
    assert call("POST", "/uploads/presign", body, user="USR-3001")[0] == 403


def test_audit_filters():
    seed_inventory()
    rid = approved_request()
    data = call("GET", "/audit", user="USR-3001", query={"entity_id": rid})[1]["data"]
    assert [a["action"] for a in data["items"]] == ["REQUEST_APPROVED", "REQUEST_CREATED"]
    assert call("GET", "/audit", user="USR-3001", query={"action": "REQUEST_CREATED"})[1]["data"]["count"] == 1
    assert call("GET", "/audit", user="USR-1001")[0] == 403
