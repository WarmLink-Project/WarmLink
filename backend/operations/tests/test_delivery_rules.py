import copy

import pytest

from common.enums import DELIVERY_STATUS as S
from operations import delivery_rules as rules
from operations.delivery_rules import RuleError

ALL = [S.ASSIGNED, S.ACCEPTED, S.PICKED_UP, S.IN_TRANSIT, S.DELIVERED]
NOW = "2026-12-18T12:00:00Z"


def make_delivery(status=S.ASSIGNED, volunteer="USR-4001"):
    return {
        "delivery_id": "DEL-0001", "allocation_id": "ALC-0001", "request_id": "REQ-0001",
        "volunteer_id": volunteer, "depot_id": "DEP-0001",
        "items": [{"resource_type": "BLANKETS", "quantity": 12}],
        "status": status,
        "status_history": [{"status": S.ASSIGNED, "at": "2026-12-18T11:00:00Z", "by": "USR-3001"}],
        "proof": None, "notes": "", "created_at": "2026-12-18T11:00:00Z", "updated_at": "2026-12-18T11:00:00Z",
    }


def code_of(fn, *a, **kw):
    with pytest.raises(RuleError) as exc:
        fn(*a, **kw)
    return exc.value.code


# ------------------------------------------------------------------ sequence and next_status

def test_sequence_matches_spec_order():
    assert list(rules.STATUS_SEQUENCE) == ALL


@pytest.mark.parametrize("current,expected", [(ALL[i], ALL[i + 1]) for i in range(4)] + [(S.DELIVERED, None)])
def test_next_status(current, expected):
    assert rules.next_status(current) == expected


def test_next_status_unknown_is_validation_error():
    assert code_of(rules.next_status, "SHIPPED") == "VALIDATION_ERROR"


# ------------------------------------------------------------------ transitions: exhaustive

@pytest.mark.parametrize("current", ALL)
@pytest.mark.parametrize("new", ALL)
def test_only_the_next_step_is_valid(current, new):
    allowed = ALL.index(new) == ALL.index(current) + 1
    assert rules.is_valid_transition(current, new) is allowed
    if allowed:
        rules.validate_transition(current, new)
    else:
        assert code_of(rules.validate_transition, current, new) == "INVALID_TRANSITION"


def test_skip_and_reverse_give_invalid_transition():
    assert code_of(rules.validate_transition, S.ASSIGNED, S.PICKED_UP) == "INVALID_TRANSITION"
    assert code_of(rules.validate_transition, S.IN_TRANSIT, S.ACCEPTED) == "INVALID_TRANSITION"


def test_same_status_is_rejected():
    assert code_of(rules.validate_transition, S.ACCEPTED, S.ACCEPTED) == "INVALID_TRANSITION"


def test_delivered_is_final():
    for new in ALL:
        assert code_of(rules.validate_transition, S.DELIVERED, new) == "INVALID_TRANSITION"


def test_unknown_new_status_is_validation_error():
    assert code_of(rules.validate_transition, S.ASSIGNED, "SHIPPED") == "VALIDATION_ERROR"
    assert code_of(rules.validate_transition, S.ASSIGNED, None) == "VALIDATION_ERROR"
    assert not rules.is_valid_transition(S.ASSIGNED, "SHIPPED")


def test_invalid_transition_message_names_the_expected_status():
    with pytest.raises(RuleError) as exc:
        rules.validate_transition(S.ASSIGNED, S.IN_TRANSIT)
    assert "ACCEPTED" in exc.value.message


# ------------------------------------------------------------------ proof

def test_proof_required_only_for_delivered():
    assert [rules.proof_required(s) for s in ALL] == [False, False, False, False, True]


def test_proof_prefix():
    assert rules.proof_prefix("USR-4001") == "proof/USR-4001/"


def test_valid_proof_key():
    assert rules.validate_proof_key("proof/USR-4001/abc.jpg", "USR-4001") == "proof/USR-4001/abc.jpg"


@pytest.mark.parametrize("key", [
    None, "", "   ", 123,
    "proof/USR-4002/abc.jpg",          # someone else's prefix
    "proof/USR-4001/",                 # prefix only
    "uploads/USR-4001/abc.jpg",        # wrong folder
    "/proof/USR-4001/abc.jpg",         # leading slash
    "proof/USR-4001/../USR-4002/x.jpg",  # traversal
    "proof/USR-4001/" + "a" * 600,     # too long
])
def test_bad_proof_keys(key):
    assert code_of(rules.validate_proof_key, key, "USR-4001") == "VALIDATION_ERROR"


def test_proof_key_prefix_is_not_a_loose_startswith():
    # USR-40010 must not match USR-4001
    assert code_of(rules.validate_proof_key, "proof/USR-40010/a.jpg", "USR-4001") == "VALIDATION_ERROR"


# ------------------------------------------------------------------ notes

def test_notes():
    assert rules.validate_notes(None) == ""
    assert rules.validate_notes("Handed to family") == "Handed to family"
    assert code_of(rules.validate_notes, 5) == "VALIDATION_ERROR"
    assert code_of(rules.validate_notes, "x" * 501) == "VALIDATION_ERROR"


# ------------------------------------------------------------------ validate_status_update (E2E-13)

def test_in_order_walk_succeeds():
    d = make_delivery()
    for new in ALL[1:]:
        kwargs = {"proof_key": "proof/USR-4001/p.jpg"} if new == S.DELIVERED else {}
        update = rules.validate_status_update(d, new, "USR-4001", **kwargs)
        d = rules.apply_status_update(d, update, "USR-4001", NOW)
    assert d["status"] == S.DELIVERED
    assert [h["status"] for h in d["status_history"]] == ALL


def test_skipping_a_step_is_invalid_transition():
    assert code_of(rules.validate_status_update, make_delivery(S.ASSIGNED), S.PICKED_UP, "USR-4001") == "INVALID_TRANSITION"


def test_delivered_without_proof_is_validation_error():
    d = make_delivery(S.IN_TRANSIT)
    assert code_of(rules.validate_status_update, d, S.DELIVERED, "USR-4001") == "VALIDATION_ERROR"
    assert code_of(rules.validate_status_update, d, S.DELIVERED, "USR-4001", proof_key="") == "VALIDATION_ERROR"


def test_delivered_with_other_volunteers_proof_is_rejected():
    d = make_delivery(S.IN_TRANSIT)
    assert code_of(rules.validate_status_update, d, S.DELIVERED, "USR-4001", proof_key="proof/USR-4002/x.jpg") == "VALIDATION_ERROR"


def test_other_volunteer_is_forbidden_even_with_valid_input():
    d = make_delivery(S.ASSIGNED, volunteer="USR-4001")
    assert code_of(rules.validate_status_update, d, S.ACCEPTED, "USR-4002") == "FORBIDDEN"


def test_forbidden_is_checked_before_transition():
    d = make_delivery(S.ASSIGNED, volunteer="USR-4001")
    assert code_of(rules.validate_status_update, d, S.DELIVERED, "USR-4002") == "FORBIDDEN"


def test_transition_checked_before_proof():
    # Skipping straight to DELIVERED without proof reports the transition problem first.
    assert code_of(rules.validate_status_update, make_delivery(S.ASSIGNED), S.DELIVERED, "USR-4001") == "INVALID_TRANSITION"


def test_proof_key_ignored_for_non_final_status():
    update = rules.validate_status_update(make_delivery(S.ASSIGNED), S.ACCEPTED, "USR-4001", proof_key="anything")
    assert update == {"status": S.ACCEPTED, "proof_key": None, "notes": None}


def test_bad_notes_rejected():
    assert code_of(rules.validate_status_update, make_delivery(), S.ACCEPTED, "USR-4001", notes=["x"]) == "VALIDATION_ERROR"


# ------------------------------------------------------------------ apply_status_update

def test_apply_does_not_mutate_input_and_sets_fields():
    d = make_delivery(S.IN_TRANSIT)
    before = copy.deepcopy(d)
    update = rules.validate_status_update(d, S.DELIVERED, "USR-4001", proof_key="proof/USR-4001/p.jpg", notes="Handed over")
    out = rules.apply_status_update(d, update, "USR-4001", NOW)
    assert d == before
    assert out["status"] == S.DELIVERED
    assert out["proof"] == {"s3_key": "proof/USR-4001/p.jpg", "uploaded_at": NOW}
    assert out["notes"] == "Handed over"
    assert out["updated_at"] == NOW
    assert out["status_history"][-1] == {"status": S.DELIVERED, "at": NOW, "by": "USR-4001"}
    assert out["created_at"] == d["created_at"]


def test_apply_keeps_existing_notes_when_none_supplied():
    d = make_delivery(S.ASSIGNED)
    d["notes"] = "Gate code 1234"
    out = rules.apply_status_update(d, rules.validate_status_update(d, S.ACCEPTED, "USR-4001"), "USR-4001", NOW)
    assert out["notes"] == "Gate code 1234"
    assert out["proof"] is None


# ------------------------------------------------------------------ creation

GOOD_BODY = {"allocation_id": "ALC-0001", "request_id": "REQ-0001", "depot_id": "DEP-0001", "volunteer_id": "USR-4001", "notes": ""}


def test_valid_create_payload():
    assert rules.validate_create_payload(GOOD_BODY) == GOOD_BODY


def test_create_payload_notes_optional():
    body = {k: v for k, v in GOOD_BODY.items() if k != "notes"}
    assert rules.validate_create_payload(body)["notes"] == ""


@pytest.mark.parametrize("field,value", [
    ("allocation_id", "ALC-1"), ("request_id", "DEP-0001"), ("depot_id", None),
    ("volunteer_id", "USR-40011"), ("request_id", 7),
])
def test_create_payload_rejects_bad_ids(field, value):
    with pytest.raises(RuleError) as exc:
        rules.validate_create_payload({**GOOD_BODY, field: value})
    assert exc.value.code == "VALIDATION_ERROR"
    assert [d["field"] for d in exc.value.details] == [field]


def test_create_payload_reports_all_problems_and_non_object():
    with pytest.raises(RuleError) as exc:
        rules.validate_create_payload({})
    assert len(exc.value.details) == 4
    assert code_of(rules.validate_create_payload, None) == "VALIDATION_ERROR"
    assert code_of(rules.validate_create_payload, []) == "VALIDATION_ERROR"


ALLOCATION = {
    "allocation_id": "ALC-0001",
    "lines": [
        {"request_id": "REQ-0001", "resource_type": "BLANKETS", "inventory_id": "INV-0001", "depot_id": "DEP-0001", "quantity": 12},
        {"request_id": "REQ-0001", "resource_type": "FOOD", "inventory_id": "INV-0003", "depot_id": "DEP-0001", "quantity": 5},
        {"request_id": "REQ-0001", "resource_type": "BLANKETS", "inventory_id": "INV-0009", "depot_id": "DEP-0001", "quantity": 3},
        {"request_id": "REQ-0001", "resource_type": "BLANKETS", "inventory_id": "INV-0002", "depot_id": "DEP-0002", "quantity": 99},
        {"request_id": "REQ-0002", "resource_type": "BLANKETS", "inventory_id": "INV-0001", "depot_id": "DEP-0001", "quantity": 40},
    ],
}


def test_items_built_from_matching_lines_and_summed():
    items = rules.build_items_from_allocation(ALLOCATION, "REQ-0001", "DEP-0001")
    assert sorted(items, key=lambda i: i["resource_type"]) == [
        {"resource_type": "BLANKETS", "quantity": 15},
        {"resource_type": "FOOD", "quantity": 5},
    ]


def test_items_other_depot_only():
    assert rules.build_items_from_allocation(ALLOCATION, "REQ-0001", "DEP-0002") == [{"resource_type": "BLANKETS", "quantity": 99}]


@pytest.mark.parametrize("request_id,depot_id", [("REQ-0001", "DEP-0003"), ("REQ-0005", "DEP-0001")])
def test_no_matching_lines_is_validation_error(request_id, depot_id):
    assert code_of(rules.build_items_from_allocation, ALLOCATION, request_id, depot_id) == "VALIDATION_ERROR"


def test_allocation_without_lines():
    assert code_of(rules.build_items_from_allocation, {}, "REQ-0001", "DEP-0001") == "VALIDATION_ERROR"


# ------------------------------------------------------------------ step 3 helpers

KEY = "11111111-1111-4111-8111-111111111111"


def test_idempotency_key():
    assert rules.validate_idempotency_key({"Idempotency-Key": KEY}) == KEY
    assert rules.validate_idempotency_key({"idempotency-key": KEY.upper()}) == KEY
    assert code_of(rules.validate_idempotency_key, {}) == "IDEMPOTENCY_KEY_REQUIRED"
    assert code_of(rules.validate_idempotency_key, None) == "IDEMPOTENCY_KEY_REQUIRED"
    assert code_of(rules.validate_idempotency_key, {"Idempotency-Key": "  "}) == "IDEMPOTENCY_KEY_REQUIRED"
    assert code_of(rules.validate_idempotency_key, {"Idempotency-Key": "abc"}) == "VALIDATION_ERROR"


def test_payload_hash_is_stable_and_sensitive():
    a = {"x": 1, "y": "z"}
    assert rules.payload_hash(a) == rules.payload_hash({"y": "z", "x": 1})
    assert rules.payload_hash(a) != rules.payload_hash({"x": 2, "y": "z"})


def test_check_object_rejects_unknown_fields():
    with pytest.raises(RuleError) as exc:
        rules.check_object({"a": 1, "b": 2}, ("a",))
    assert exc.value.details == [{"field": "b", "issue": "unknown field"}]
    assert code_of(rules.check_object, "text", ("a",)) == "VALIDATION_ERROR"


def test_status_body_fields():
    assert rules.validate_status_body({"status": S.ACCEPTED}) == {"status": S.ACCEPTED}
    assert code_of(rules.validate_status_body, {"status": S.ACCEPTED, "version": 2}) == "VALIDATION_ERROR"


def test_delivery_id():
    assert rules.validate_delivery_id("DEL-0001") == "DEL-0001"
    for bad in (None, "DEL-1", "REQ-0001", "DEL-00011"):
        assert code_of(rules.validate_delivery_id, bad) == "VALIDATION_ERROR"


def test_list_query_defaults_and_roles():
    assert rules.validate_list_query(None, "NGO", "USR-3001") == {"status": None, "volunteer_id": None, "limit": 50}
    assert rules.validate_list_query({"volunteer_id": "USR-4002", "limit": "100"}, "NGO", "USR-3001")["volunteer_id"] == "USR-4002"
    assert rules.validate_list_query({}, "VOLUNTEER", "USR-4001")["volunteer_id"] == "USR-4001"
    assert code_of(rules.validate_list_query, {"volunteer_id": "USR-4002"}, "VOLUNTEER", "USR-4001") == "FORBIDDEN"


def test_list_query_reports_every_problem():
    with pytest.raises(RuleError) as exc:
        rules.validate_list_query({"status": "X", "limit": "0", "volunteer_id": "q"}, "NGO", "USR-3001")
    assert {d["field"] for d in exc.value.details} == {"status", "limit", "volunteer_id"}
