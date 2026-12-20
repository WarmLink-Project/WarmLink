import pytest

from common.enums import DELIVERY_STATUS as S
from operations import deliveries_handler as h
from operations.tests.fakes import (
    DONOR, KEY1, KEY2, NEW_BODY, NGO, REQUESTER, VOL1, VOL2, Backend, error_code, event, make_deps, parse,
)


@pytest.fixture
def b():
    return Backend()


@pytest.fixture
def deps(b):
    return make_deps(b)


def create(deps, body=None, caller=NGO, key=KEY1):
    return h.create_delivery(event(caller, NEW_BODY if body is None else body, key), deps=deps)


def patch(deps, delivery_id, body, caller=VOL1):
    return h.update_delivery_status(event(caller, body, path_id=delivery_id), deps=deps)


def seed_delivery(deps):
    status, body = parse(create(deps))
    assert status == 201
    return body["data"]["delivery_id"]


# ======================================================================= POST /deliveries

class TestCreate:
    def test_happy_path(self, b, deps):
        status, body = parse(create(deps))
        d = body["data"]
        assert status == 201 and body["success"] is True
        assert d["delivery_id"] == "DEL-0001"
        assert d["status"] == S.ASSIGNED
        assert d["volunteer_id"] == "USR-4001"
        assert d["pickup_location"] == {"lat": 28.6315, "lng": 77.2167}
        assert d["drop_location"] == {"lat": 28.6562, "lng": 77.2410, "address": "Old Delhi"}
        assert sorted(d["items"], key=lambda i: i["resource_type"]) == [
            {"resource_type": "BLANKETS", "quantity": 12}, {"resource_type": "FOOD", "quantity": 5}]
        assert d["status_history"] == [{"status": S.ASSIGNED, "at": d["created_at"], "by": "USR-3001"}]
        assert d["proof"] is None and d["notes"] == "Gate B"
        assert d["created_at"] == d["updated_at"]
        assert b.deliveries["DEL-0001"] == d

    def test_writes_audit_event(self, b, deps):
        create(deps)
        assert [(a["action"], a["entity_id"], a["actor_id"]) for a in b.audit] == [("DELIVERY_ASSIGNED", "DEL-0001", "USR-3001")]

    def test_idempotent_replay_returns_original_and_writes_nothing(self, b, deps):
        first = parse(create(deps))
        writes = b.write_count
        second = parse(create(deps))
        assert second == first
        assert b.write_count == writes and len(b.deliveries) == 1 and b.counter == 1

    def test_same_key_different_payload_is_validation_error(self, deps):
        create(deps)
        assert error_code(create(deps, {**NEW_BODY, "notes": "different"})) == "VALIDATION_ERROR"

    def test_same_key_other_user_is_not_a_replay(self, b, deps):
        create(deps, key=KEY1)
        b.users["USR-3002"] = {"user_id": "USR-3002", "role": "NGO"}
        # different user + same key: no stored record for them, so it proceeds and hits the duplicate rule
        resp = create(deps, caller={"user_id": "USR-3002", "role": "NGO"}, key=KEY1)
        assert error_code(resp) == "ALREADY_EXISTS"

    def test_new_key_for_same_triple_is_already_exists(self, deps):
        create(deps, key=KEY1)
        assert error_code(create(deps, key=KEY2)) == "ALREADY_EXISTS"
        status, _ = parse(create(deps, key=KEY2))
        assert status == 409

    def test_missing_idempotency_key(self, deps):
        assert error_code(create(deps, key=None)) == "IDEMPOTENCY_KEY_REQUIRED"

    def test_header_name_is_case_insensitive(self, deps):
        e = event(NGO, NEW_BODY)
        e["headers"]["idempotency-key"] = KEY1
        assert parse(h.create_delivery(e, deps=deps))[0] == 201

    def test_non_uuid_key(self, deps):
        assert error_code(create(deps, key="not-a-uuid")) == "VALIDATION_ERROR"

    @pytest.mark.parametrize("caller", [VOL1, DONOR, REQUESTER])
    def test_only_ngo_may_create(self, deps, caller):
        resp = create(deps, caller=caller)
        assert parse(resp)[0] == 403 and error_code(resp) == "FORBIDDEN"

    def test_unauthenticated(self, deps):
        resp = h.create_delivery(event(None, NEW_BODY, KEY1), deps=deps)
        assert parse(resp)[0] == 401 and error_code(resp) == "UNAUTHENTICATED"

    @pytest.mark.parametrize("body", [{}, {**NEW_BODY, "request_id": "bad"}, {**NEW_BODY, "extra": 1}, [], {**NEW_BODY, "notes": "x" * 501}])
    def test_bad_body(self, deps, body):
        assert error_code(create(deps, body)) == "VALIDATION_ERROR"

    def test_invalid_json_and_missing_body(self, deps):
        assert error_code(h.create_delivery(event(NGO, key=KEY1, raw_body="{nope"), deps=deps)) == "VALIDATION_ERROR"
        assert error_code(h.create_delivery(event(NGO, key=KEY1), deps=deps)) == "VALIDATION_ERROR"

    @pytest.mark.parametrize("field,value", [("allocation_id", "ALC-9999"), ("request_id", "REQ-9999"), ("depot_id", "DEP-9999")])
    def test_unknown_entities_are_not_found(self, deps, field, value):
        resp = create(deps, {**NEW_BODY, field: value})
        assert parse(resp)[0] == 404 and error_code(resp) == "NOT_FOUND"

    def test_volunteer_must_be_a_volunteer(self, deps):
        assert error_code(create(deps, {**NEW_BODY, "volunteer_id": "USR-2001"})) == "VALIDATION_ERROR"   # donor
        assert error_code(create(deps, {**NEW_BODY, "volunteer_id": "USR-4999"})) == "VALIDATION_ERROR"   # unknown

    def test_allocation_without_matching_lines(self, b, deps):
        b.depots["DEP-0002"] = {"depot_id": "DEP-0002", "name": "Rohini", "lat": 28.7, "lng": 77.0}
        assert error_code(create(deps, {**NEW_BODY, "depot_id": "DEP-0002"})) == "VALIDATION_ERROR"

    def test_failed_validation_does_not_consume_an_id(self, b, deps):
        create(deps, {**NEW_BODY, "volunteer_id": "USR-2001"})
        assert b.counter == 0


# ======================================================================= GET /deliveries

class TestList:
    def make_two(self, b, deps):
        create(deps, key=KEY1)
        b.requests["REQ-0002"] = {**b.requests["REQ-0001"], "request_id": "REQ-0002"}
        b.allocations["ALC-0001"]["lines"].append(
            {"request_id": "REQ-0002", "resource_type": "BLANKETS", "inventory_id": "INV-0001", "depot_id": "DEP-0001", "quantity": 3})
        create(deps, {**NEW_BODY, "request_id": "REQ-0002", "volunteer_id": "USR-4002"}, key=KEY2)

    def test_ngo_sees_all_newest_first(self, b, deps):
        self.make_two(b, deps)
        status, body = parse(h.list_deliveries(event(NGO), deps=deps))
        assert status == 200
        assert body["data"]["count"] == 2
        assert [d["delivery_id"] for d in body["data"]["items"]] == ["DEL-0002", "DEL-0001"]

    def test_ngo_filters(self, b, deps):
        self.make_two(b, deps)
        by_vol = parse(h.list_deliveries(event(NGO, query={"volunteer_id": "USR-4002"}), deps=deps))[1]["data"]
        assert [d["delivery_id"] for d in by_vol["items"]] == ["DEL-0002"]
        none = parse(h.list_deliveries(event(NGO, query={"status": S.DELIVERED}), deps=deps))[1]["data"]
        assert none == {"items": [], "count": 0}

    def test_volunteer_sees_only_own(self, b, deps):
        self.make_two(b, deps)
        data = parse(h.list_deliveries(event(VOL1), deps=deps))[1]["data"]
        assert [d["volunteer_id"] for d in data["items"]] == ["USR-4001"]

    def test_volunteer_cannot_list_someone_else(self, b, deps):
        self.make_two(b, deps)
        assert error_code(h.list_deliveries(event(VOL1, query={"volunteer_id": "USR-4002"}), deps=deps)) == "FORBIDDEN"
        ok = h.list_deliveries(event(VOL1, query={"volunteer_id": "USR-4001"}), deps=deps)
        assert parse(ok)[0] == 200

    def test_limit(self, b, deps):
        self.make_two(b, deps)
        data = parse(h.list_deliveries(event(NGO, query={"limit": "1"}), deps=deps))[1]["data"]
        assert data["count"] == 1

    @pytest.mark.parametrize("query", [{"limit": "0"}, {"limit": "101"}, {"limit": "abc"}, {"status": "SHIPPED"}, {"volunteer_id": "x"}])
    def test_bad_query(self, deps, query):
        assert error_code(h.list_deliveries(event(NGO, query=query), deps=deps)) == "VALIDATION_ERROR"

    @pytest.mark.parametrize("caller", [DONOR, REQUESTER])
    def test_other_roles_forbidden(self, deps, caller):
        assert error_code(h.list_deliveries(event(caller), deps=deps)) == "FORBIDDEN"

    def test_empty(self, deps):
        assert parse(h.list_deliveries(event(NGO), deps=deps))[1]["data"] == {"items": [], "count": 0}


# ======================================================================= GET /deliveries/{id}

class TestGet:
    def test_ngo_and_owner_can_read(self, deps):
        did = seed_delivery(deps)
        for caller in (NGO, VOL1):
            status, body = parse(h.get_delivery(event(caller, path_id=did), deps=deps))
            assert status == 200 and body["data"]["delivery_id"] == did
            assert body["data"]["proof_url"] is None

    def test_other_volunteer_forbidden(self, deps):
        did = seed_delivery(deps)
        resp = h.get_delivery(event(VOL2, path_id=did), deps=deps)
        assert parse(resp)[0] == 403 and error_code(resp) == "FORBIDDEN"

    def test_not_found_beats_forbidden(self, deps):
        assert error_code(h.get_delivery(event(VOL2, path_id="DEL-0099"), deps=deps)) == "NOT_FOUND"

    def test_bad_id(self, deps):
        assert error_code(h.get_delivery(event(NGO, path_id="nope"), deps=deps)) == "VALIDATION_ERROR"

    def test_donor_forbidden(self, deps):
        did = seed_delivery(deps)
        assert error_code(h.get_delivery(event(DONOR, path_id=did), deps=deps)) == "FORBIDDEN"

    def test_proof_url_once_delivered(self, deps):
        did = seed_delivery(deps)
        walk_to_delivered(deps, did)
        data = parse(h.get_delivery(event(NGO, path_id=did), deps=deps))[1]["data"]
        assert data["proof_url"].startswith("https://example.invalid/proof/USR-4001/")


# ======================================================================= PATCH /deliveries/{id}/status

PROOF = "proof/USR-4001/abc.jpg"


def walk_to_delivered(deps, did):
    for s in (S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT):
        assert parse(patch(deps, did, {"status": s}))[0] == 200
    return patch(deps, did, {"status": S.DELIVERED, "proof_key": PROOF, "notes": "Handed to family"})


class TestUpdateStatus:
    def test_walk_all_five_statuses(self, b, deps):
        did = seed_delivery(deps)
        for s in (S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT):
            status, body = parse(patch(deps, did, {"status": s}))
            assert status == 200 and body["data"]["status"] == s
        status, body = parse(patch(deps, did, {"status": S.DELIVERED, "proof_key": PROOF, "notes": "Handed to family"}))
        d = body["data"]
        assert status == 200 and d["status"] == S.DELIVERED
        assert d["proof"]["s3_key"] == PROOF and d["notes"] == "Handed to family"
        assert [x["status"] for x in d["status_history"]] == [S.ASSIGNED, S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT, S.DELIVERED]
        assert b.deliveries[did] == d

    def test_delivered_updates_request(self, b, deps):
        did = seed_delivery(deps)
        walk_to_delivered(deps, did)
        req = b.requests["REQ-0001"]
        assert [i["quantity_delivered"] for i in req["items"]] == [12, 5]
        assert req["status"] == "FULFILLED"

    def test_request_not_fulfilled_when_items_remain(self, b, deps):
        b.requests["REQ-0001"]["items"][0]["quantity_requested"] = 20     # 12 allocated of 20 requested
        did = seed_delivery(deps)
        walk_to_delivered(deps, did)
        assert b.requests["REQ-0001"]["status"] == "ALLOCATED"
        assert b.requests["REQ-0001"]["items"][0]["quantity_delivered"] == 12

    def test_audit_trail(self, b, deps):
        did = seed_delivery(deps)
        patch(deps, did, {"status": S.ACCEPTED})
        last = b.audit[-1]
        assert last["action"] == "DELIVERY_STATUS_CHANGED" and last["actor_id"] == "USR-4001"
        assert last["details"] == {"from": S.ASSIGNED, "to": S.ACCEPTED, "request_id": "REQ-0001"}

    def test_skipping_is_invalid_transition_and_changes_nothing(self, b, deps):
        did = seed_delivery(deps)
        resp = patch(deps, did, {"status": S.PICKED_UP})
        assert parse(resp)[0] == 409 and error_code(resp) == "INVALID_TRANSITION"
        assert b.deliveries[did]["status"] == S.ASSIGNED

    def test_going_back_and_repeating(self, deps):
        did = seed_delivery(deps)
        patch(deps, did, {"status": S.ACCEPTED})
        assert error_code(patch(deps, did, {"status": S.ASSIGNED})) == "INVALID_TRANSITION"
        assert error_code(patch(deps, did, {"status": S.ACCEPTED})) == "INVALID_TRANSITION"

    def test_delivered_without_proof(self, b, deps):
        did = seed_delivery(deps)
        for s in (S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT):
            patch(deps, did, {"status": s})
        resp = patch(deps, did, {"status": S.DELIVERED})
        assert parse(resp)[0] == 400 and error_code(resp) == "VALIDATION_ERROR"
        assert b.deliveries[did]["status"] == S.IN_TRANSIT
        assert b.requests["REQ-0001"]["status"] == "ALLOCATED"

    def test_proof_under_someone_elses_prefix(self, deps):
        did = seed_delivery(deps)
        for s in (S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT):
            patch(deps, did, {"status": s})
        assert error_code(patch(deps, did, {"status": S.DELIVERED, "proof_key": "proof/USR-4002/x.jpg"})) == "VALIDATION_ERROR"

    def test_nothing_changes_after_delivered(self, deps):
        did = seed_delivery(deps)
        walk_to_delivered(deps, did)
        assert error_code(patch(deps, did, {"status": S.DELIVERED, "proof_key": PROOF})) == "INVALID_TRANSITION"

    def test_other_volunteer_forbidden(self, b, deps):
        did = seed_delivery(deps)
        resp = patch(deps, did, {"status": S.ACCEPTED}, caller=VOL2)
        assert parse(resp)[0] == 403 and error_code(resp) == "FORBIDDEN"
        assert b.deliveries[did]["status"] == S.ASSIGNED

    @pytest.mark.parametrize("caller", [NGO, DONOR, REQUESTER])
    def test_only_volunteers_may_update(self, deps, caller):
        did = seed_delivery(deps)
        assert error_code(patch(deps, did, {"status": S.ACCEPTED}, caller=caller)) == "FORBIDDEN"

    def test_not_found_and_bad_id(self, deps):
        assert error_code(patch(deps, "DEL-0099", {"status": S.ACCEPTED})) == "NOT_FOUND"
        assert error_code(patch(deps, "bad", {"status": S.ACCEPTED})) == "VALIDATION_ERROR"

    @pytest.mark.parametrize("body", [{}, {"status": "SHIPPED"}, {"status": S.ACCEPTED, "extra": 1}, {"status": S.ACCEPTED, "notes": 5}, []])
    def test_bad_bodies(self, deps, body):
        did = seed_delivery(deps)
        assert error_code(patch(deps, did, body)) == "VALIDATION_ERROR"

    def test_proof_key_on_non_final_step_is_ignored(self, b, deps):
        did = seed_delivery(deps)
        status, body = parse(patch(deps, did, {"status": S.ACCEPTED, "proof_key": "whatever"}))
        assert status == 200 and body["data"]["proof"] is None

    def test_concurrent_change_gives_invalid_transition(self, b, deps):
        did = seed_delivery(deps)

        def sneak(backend):          # another request wins the race between our read and our write
            backend.deliveries[did]["status"] = S.ACCEPTED
            backend.before_write = None
        b.before_write = sneak
        assert error_code(patch(deps, did, {"status": S.ACCEPTED})) == "INVALID_TRANSITION"

    def test_request_version_conflict_gives_stale_version(self, b, deps):
        did = seed_delivery(deps)
        for s in (S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT):
            patch(deps, did, {"status": s})
        b.stale_next_tx = True
        resp = patch(deps, did, {"status": S.DELIVERED, "proof_key": PROOF})
        assert parse(resp)[0] == 409 and error_code(resp) == "STALE_VERSION"
        assert b.deliveries[did]["status"] == S.IN_TRANSIT
        # retry succeeds
        assert parse(patch(deps, did, {"status": S.DELIVERED, "proof_key": PROOF}))[0] == 200
