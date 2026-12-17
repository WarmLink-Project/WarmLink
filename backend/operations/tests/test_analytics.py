import pytest

from operations import analytics
from operations import analytics_handler as ah
from operations.tests.fakes import DONOR, NGO, REQUESTER, VOL1, Backend, error_code, event, make_deps, parse


def req(rid, status, severity, beneficiaries, items):
    return {"request_id": rid, "status": status, "severity": severity, "beneficiaries": beneficiaries,
            "items": [{"resource_type": t, "quantity_requested": r, "quantity_allocated": a, "quantity_delivered": d} for t, r, a, d in items]}


REQUESTS = [
    req("REQ-0001", "APPROVED", "HIGH", 12, [("BLANKETS", 12, 0, 0)]),
    req("REQ-0002", "FULFILLED", "CRITICAL", 40, [("BLANKETS", 40, 40, 40)]),
    req("REQ-0003", "REJECTED", "LOW", 6, [("BLANKETS", 10, 0, 0)]),
    req("REQ-0004", "PARTIALLY_FULFILLED", "MEDIUM", 8, [("FOOD", 10, 6, 3), ("WINTER_CLOTHES", 4, 4, 4)]),
]
DELIVERIES = [{"status": "ASSIGNED"}, {"status": "IN_TRANSIT"}, {"status": "DELIVERED"}]
INVENTORY = [
    {"resource_type": "BLANKETS", "quantity_available": 50}, {"resource_type": "BLANKETS", "quantity_available": 30},
    {"resource_type": "FOOD", "quantity_available": 20}, {"resource_type": "WINTER_CLOTHES", "quantity_available": 5},
]
DONATIONS = [
    {"items": [{"resource_type": "BLANKETS", "quantity": 100}, {"resource_type": "FOOD", "quantity": 30}]},
    {"items": [{"resource_type": "BLANKETS", "quantity": 50}]},
]


class TestSummary:
    def test_values_computed_by_hand(self):
        s = analytics.summarize(REQUESTS, DELIVERIES, INVENTORY)
        assert s["requests"]["total"] == 4
        assert s["requests"]["by_status"] == {"APPROVED": 1, "FULFILLED": 1, "PARTIALLY_FULFILLED": 1, "REJECTED": 1}
        assert s["requests"]["by_severity"] == {"CRITICAL": 1, "HIGH": 1, "LOW": 1, "MEDIUM": 1}
        assert s["beneficiaries_total"] == 60            # 12 + 40 + 8, rejected excluded
        assert s["deliveries"] == {"total": 3, "by_status": {"ASSIGNED": 1, "DELIVERED": 1, "IN_TRANSIT": 1}}
        assert s["fulfillment_rate"] == 0.7121           # 47 delivered / 66 requested
        assert s["inventory_totals"] == {"BLANKETS": 80, "FOOD": 20, "WINTER_CLOTHES": 5}

    def test_exact_key_set_matches_contract(self):
        s = analytics.summarize(REQUESTS, DELIVERIES, INVENTORY)
        assert set(s) == {"requests", "beneficiaries_total", "deliveries", "fulfillment_rate", "inventory_totals"}
        assert set(s["requests"]) == {"total", "by_status", "by_severity"}
        assert set(s["deliveries"]) == {"total", "by_status"}

    def test_empty_data(self):
        s = analytics.summarize([], [], [])
        assert s == {"requests": {"total": 0, "by_status": {}, "by_severity": {}}, "beneficiaries_total": 0,
                     "deliveries": {"total": 0, "by_status": {}}, "fulfillment_rate": 0.0, "inventory_totals": {}}

    def test_only_rejected_requests_gives_zero_rate(self):
        only_rejected = [req("REQ-0003", "REJECTED", "LOW", 6, [("BLANKETS", 10, 0, 0)])]
        assert analytics.fulfillment_rate(only_rejected) == 0.0
        assert analytics.summarize(only_rejected, [], [])["beneficiaries_total"] == 0

    def test_full_delivery_is_one(self):
        assert analytics.fulfillment_rate([REQUESTS[1]]) == 1.0

    def test_missing_fields_do_not_crash(self):
        assert analytics.summarize([{"request_id": "REQ-0009"}], [{}], [{}])["requests"]["total"] == 1


class TestResources:
    def test_rows_computed_by_hand(self):
        rows = {r["resource_type"]: r for r in analytics.resource_breakdown(REQUESTS, INVENTORY, DONATIONS)["resources"]}
        assert rows["BLANKETS"] == {"resource_type": "BLANKETS", "requested": 52, "allocated": 40, "delivered": 40, "available": 80, "donated": 150}
        assert rows["WINTER_CLOTHES"] == {"resource_type": "WINTER_CLOTHES", "requested": 4, "allocated": 4, "delivered": 4, "available": 5, "donated": 0}
        assert rows["FOOD"] == {"resource_type": "FOOD", "requested": 10, "allocated": 6, "delivered": 3, "available": 20, "donated": 30}

    def test_always_three_rows_in_enum_order(self):
        rows = analytics.resource_breakdown([], [], [])["resources"]
        assert [r["resource_type"] for r in rows] == ["BLANKETS", "WINTER_CLOTHES", "FOOD"]
        assert all(v == 0 for r in rows for k, v in r.items() if k != "resource_type")

    def test_unknown_resource_types_are_ignored(self):
        odd = [req("REQ-0005", "APPROVED", "LOW", 1, [("FIREWOOD", 9, 9, 9)])]
        rows = analytics.resource_breakdown(odd, [{"resource_type": "FIREWOOD", "quantity_available": 5}], [])["resources"]
        assert len(rows) == 3 and all(r["requested"] == 0 and r["available"] == 0 for r in rows)


class TestHandlers:
    @pytest.fixture
    def deps(self):
        b = Backend()
        b.requests = {r["request_id"]: r for r in REQUESTS}
        b.inventory, b.donations = INVENTORY, DONATIONS
        b.deliveries = {f"DEL-000{i}": {**d, "delivery_id": f"DEL-000{i}"} for i, d in enumerate(DELIVERIES, 1)}
        return make_deps(b)

    @pytest.mark.parametrize("caller", [NGO, DONOR])
    def test_summary_allowed_roles(self, deps, caller):
        status, body = parse(ah.get_summary(event(caller), deps=deps))
        assert status == 200 and body["success"] is True
        assert body["data"]["requests"]["total"] == 4 and body["data"]["fulfillment_rate"] == 0.7121

    @pytest.mark.parametrize("caller", [NGO, DONOR])
    def test_resources_allowed_roles(self, deps, caller):
        status, body = parse(ah.get_resources(event(caller), deps=deps))
        assert status == 200 and len(body["data"]["resources"]) == 3

    @pytest.mark.parametrize("fn", [ah.get_summary, ah.get_resources])
    @pytest.mark.parametrize("caller", [VOL1, REQUESTER])
    def test_other_roles_forbidden(self, deps, fn, caller):
        resp = fn(event(caller), deps=deps)
        assert parse(resp)[0] == 403 and error_code(resp) == "FORBIDDEN"

    def test_unauthenticated(self, deps):
        assert parse(ah.get_summary(event(None), deps=deps))[0] == 401

    def test_empty_backend(self):
        status, body = parse(ah.get_summary(event(NGO), deps=make_deps(Backend())))
        assert status == 200 and body["data"]["requests"]["total"] == 1   # Backend seeds REQ-0001
