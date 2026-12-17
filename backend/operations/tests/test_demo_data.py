import json
import re
from datetime import datetime

import pytest

from operations import analytics, delivery_rules as rules, demo_data, map_handler
from operations.demo_data import build_dataset, depot_records

NOW = datetime(2026, 12, 18, 12, 0, 0)
ID_RE = re.compile(r"^(USR|REQ|DON|INV|ALC|DEL|DEP|AUD)-[0-9]{4}$")

REQUEST_KEYS = {"request_id", "requester_id", "description", "language", "location", "beneficiaries", "vulnerable_groups",
                "severity", "items", "image_keys", "ai_extraction", "status", "verification", "approved_at", "version",
                "created_at", "updated_at"}
INVENTORY_KEYS = {"inventory_id", "resource_type", "depot_id", "depot_name", "location", "quantity_available", "version", "updated_at"}
DONATION_KEYS = {"donation_id", "donor_id", "depot_id", "items", "note", "status", "created_at"}
ALLOCATION_KEYS = {"allocation_id", "created_by", "solver_used", "fallback_used", "status", "lines", "created_at"}
DELIVERY_KEYS = {"delivery_id", "allocation_id", "request_id", "volunteer_id", "depot_id", "pickup_location", "drop_location",
                 "items", "status", "status_history", "proof", "notes", "created_at", "updated_at"}
AUDIT_KEYS = {"audit_id", "actor_id", "actor_role", "action", "entity_type", "entity_id", "details", "created_at"}


@pytest.fixture(scope="module")
def default():
    return build_dataset(NOW)


@pytest.fixture(scope="module")
def demo():
    return build_dataset(NOW, with_deliveries=True)


def by(items, key):
    return {i[key]: i for i in items}


# ============================================================ default profile == section 11.4

class TestDefaultProfile:
    def test_only_requests_and_inventory_are_seeded(self, default):
        assert {t: len(v) for t, v in default.tables.items() if v} == {"requests": 8, "inventory": 9}

    def test_depots(self):
        assert depot_records() == [
            {"depot_id": "DEP-0001", "name": "Connaught Place", "lat": 28.6315, "lng": 77.2167},
            {"depot_id": "DEP-0002", "name": "Rohini", "lat": 28.7380, "lng": 77.0822},
            {"depot_id": "DEP-0003", "name": "Dwarka", "lat": 28.5921, "lng": 77.0460},
        ]

    def test_inventory_matrix(self, default):
        inv = by(default.tables["inventory"], "inventory_id")
        expected = {
            "INV-0001": ("BLANKETS", "DEP-0001", 40), "INV-0002": ("BLANKETS", "DEP-0002", 30), "INV-0003": ("BLANKETS", "DEP-0003", 20),
            "INV-0004": ("WINTER_CLOTHES", "DEP-0001", 25), "INV-0005": ("WINTER_CLOTHES", "DEP-0002", 15), "INV-0006": ("WINTER_CLOTHES", "DEP-0003", 10),
            "INV-0007": ("FOOD", "DEP-0001", 60), "INV-0008": ("FOOD", "DEP-0002", 40), "INV-0009": ("FOOD", "DEP-0003", 30),
        }
        assert {k: (v["resource_type"], v["depot_id"], v["quantity_available"]) for k, v in inv.items()} == expected
        assert analytics.inventory_totals(default.tables["inventory"]) == {"BLANKETS": 90, "FOOD": 130, "WINTER_CLOTHES": 50}

    def test_inventory_location_matches_depot(self, default):
        depots = by(depot_records(), "depot_id")
        for inv in default.tables["inventory"]:
            d = depots[inv["depot_id"]]
            assert inv["location"] == {"lat": d["lat"], "lng": d["lng"]} and inv["depot_name"] == d["name"]

    def test_request_table(self, default):
        got = [(r["request_id"], r["location"]["area_label"], r["location"]["lat"], r["location"]["lng"], r["beneficiaries"],
                r["severity"], r["vulnerable_groups"], [(i["resource_type"], i["quantity_requested"]) for i in r["items"]], r["status"])
               for r in default.tables["requests"]]
        assert got == [
            ("REQ-0001", "Old Delhi", 28.6562, 77.2410, 12, "HIGH", ["CHILDREN"], [("BLANKETS", 15), ("FOOD", 24)], "APPROVED"),
            ("REQ-0002", "Yamuna Pushta", 28.6700, 77.2500, 40, "CRITICAL", ["HOMELESS", "CHILDREN"], [("BLANKETS", 40), ("WINTER_CLOTHES", 30)], "APPROVED"),
            ("REQ-0003", "Okhla", 28.5355, 77.2750, 8, "MEDIUM", ["ELDERLY"], [("WINTER_CLOTHES", 10)], "APPROVED"),
            ("REQ-0004", "Mehrauli", 28.5244, 77.1855, 20, "HIGH", ["ELDERLY", "DISABLED"], [("BLANKETS", 25), ("FOOD", 40)], "APPROVED"),
            ("REQ-0005", "Najafgarh", 28.6090, 76.9855, 15, "MEDIUM", ["CHILDREN"], [("FOOD", 30)], "PENDING_VERIFICATION"),
            ("REQ-0006", "Shahdara", 28.6700, 77.2890, 6, "LOW", [], [("FOOD", 8)], "PENDING_VERIFICATION"),
            ("REQ-0007", "Karol Bagh", 28.6519, 77.1909, 10, "HIGH", ["PREGNANT"], [("BLANKETS", 12)], "REJECTED"),
            ("REQ-0008", "Saket", 28.5245, 77.2066, 25, "HIGH", ["CHILDREN"], [("BLANKETS", 20), ("WINTER_CLOTHES", 20)], "APPROVED"),
        ]

    def test_documented_scarcity(self, default):
        approved = [r for r in default.tables["requests"] if r["status"] == "APPROVED"]
        demand = lambda t: sum(i["quantity_requested"] for r in approved for i in r["items"] if i["resource_type"] == t)  # noqa: E731
        assert (demand("BLANKETS"), demand("WINTER_CLOTHES")) == (100, 60)

    def test_nothing_allocated_or_delivered_yet(self, default):
        assert all(i["quantity_allocated"] == 0 and i["quantity_delivered"] == 0 for r in default.tables["requests"] for i in r["items"])

    def test_approved_at_is_1_to_48_hours_before_now_and_varies(self, default):
        hours = []
        for r in default.tables["requests"]:
            if r["status"] == "APPROVED":
                delta = (NOW - datetime.fromisoformat(r["approved_at"].replace("Z", ""))).total_seconds() / 3600
                assert 1 <= delta <= 48
                hours.append(delta)
            else:
                assert r["approved_at"] is None
        assert len(set(hours)) == len(hours)

    def test_verification_blocks(self, default):
        for r in default.tables["requests"]:
            v = r["verification"]
            if r["status"] == "PENDING_VERIFICATION":
                assert v is None
            else:
                assert v["verified_by"] == "USR-3001" and v["decision"] == ("APPROVE" if r["status"] == "APPROVED" else "REJECT")

    def test_requesters_are_the_two_demo_requesters(self, default):
        assert {r["requester_id"] for r in default.tables["requests"]} == {"USR-1001", "USR-1002"}

    def test_exact_field_sets(self, default):
        assert all(set(r) == REQUEST_KEYS for r in default.tables["requests"])
        assert all(set(i) == INVENTORY_KEYS for i in default.tables["inventory"])

    def test_counters_continue_after_the_seed(self, default):
        assert default.counters == {"REQ": 8, "INV": 9, "DEP": 3}

    def test_deterministic_for_a_given_now(self):
        assert build_dataset(NOW) == build_dataset(NOW)
        assert build_dataset(NOW, True) == build_dataset(NOW, True)


# ============================================================ with_deliveries profile

class TestDemoProfile:
    def test_row_counts(self, demo):
        assert {t: len(v) for t, v in demo.tables.items() if v} == {
            "requests": 8, "inventory": 9, "donations": 3, "allocations": 1, "deliveries": 7, "audit": len(demo.tables["audit"])}
        assert demo.counters == {"REQ": 8, "INV": 9, "DEP": 3, "DON": 3, "ALC": 1, "DEL": 7, "AUD": len(demo.tables["audit"])}

    def test_exact_field_sets(self, demo):
        for table, keys in (("requests", REQUEST_KEYS), ("inventory", INVENTORY_KEYS), ("donations", DONATION_KEYS),
                            ("allocations", ALLOCATION_KEYS), ("deliveries", DELIVERY_KEYS), ("audit", AUDIT_KEYS)):
            assert all(set(row) == keys for row in demo.tables[table]), table

    def test_ids_are_well_formed_and_unique(self, demo):
        for table, key in (("requests", "request_id"), ("inventory", "inventory_id"), ("donations", "donation_id"),
                           ("allocations", "allocation_id"), ("deliveries", "delivery_id"), ("audit", "audit_id")):
            ids = [row[key] for row in demo.tables[table]]
            assert len(ids) == len(set(ids)) and all(ID_RE.match(i) for i in ids), table

    def test_stock_never_negative_and_fully_used_where_scarce(self, demo):
        totals = analytics.inventory_totals(demo.tables["inventory"])
        assert all(v >= 0 for v in totals.values())
        assert totals == {"BLANKETS": 0, "WINTER_CLOTHES": 0, "FOOD": 66}

    def test_inventory_conservation(self, demo, default):
        allocated = {}
        for line in demo.tables["allocations"][0]["lines"]:
            allocated[line["inventory_id"]] = allocated.get(line["inventory_id"], 0) + line["quantity"]
        before = by(default.tables["inventory"], "inventory_id")
        for inv in demo.tables["inventory"]:
            assert inv["quantity_available"] == before[inv["inventory_id"]]["quantity_available"] - allocated.get(inv["inventory_id"], 0)

    def test_quantities_are_consistent(self, demo):
        for r in demo.tables["requests"]:
            for i in r["items"]:
                assert 0 <= i["quantity_delivered"] <= i["quantity_allocated"] <= i["quantity_requested"]

    def test_allocation_lines_match_requests(self, demo):
        lines = demo.tables["allocations"][0]["lines"]
        for r in demo.tables["requests"]:
            for i in r["items"]:
                got = sum(l["quantity"] for l in lines if l["request_id"] == r["request_id"] and l["resource_type"] == i["resource_type"])
                assert got == i["quantity_allocated"]

    def test_only_approved_requests_were_allocated(self, demo, default):
        approved = {r["request_id"] for r in default.tables["requests"] if r["status"] == "APPROVED"}
        assert {l["request_id"] for l in demo.tables["allocations"][0]["lines"]} <= approved

    def test_request_statuses_follow_decision_d1(self, demo):
        assert {r["request_id"]: r["status"] for r in demo.tables["requests"]} == {
            "REQ-0001": "ALLOCATED", "REQ-0002": "ALLOCATED", "REQ-0003": "FULFILLED", "REQ-0004": "PARTIALLY_FULFILLED",
            "REQ-0005": "PENDING_VERIFICATION", "REQ-0006": "PENDING_VERIFICATION", "REQ-0007": "REJECTED", "REQ-0008": "PARTIALLY_FULFILLED"}

    def test_every_delivery_status_is_present(self, demo):
        statuses = [d["status"] for d in demo.tables["deliveries"]]
        assert set(statuses) == set(rules.STATUS_SEQUENCE)
        assert statuses.count("DELIVERED") >= 2                      # completed deliveries
        assert len([s for s in statuses if s != "DELIVERED"]) >= 2   # pending deliveries
        assert {d["volunteer_id"] for d in demo.tables["deliveries"]} == {"USR-4001", "USR-4002"}

    def test_delivery_history_follows_the_rules(self, demo):
        for d in demo.tables["deliveries"]:
            seq = rules.STATUS_SEQUENCE[: rules.STATUS_SEQUENCE.index(d["status"]) + 1]
            assert [h["status"] for h in d["status_history"]] == list(seq)
            for prev, cur in zip(seq, seq[1:]):
                rules.validate_transition(prev, cur)
            times = [h["at"] for h in d["status_history"]]
            assert times == sorted(times) and d["updated_at"] == times[-1] and d["created_at"] == times[0]
            assert d["status_history"][0]["by"] == "USR-3001"
            assert all(h["by"] == d["volunteer_id"] for h in d["status_history"][1:])
            assert d["updated_at"] <= "2026-12-18T12:00:00Z"

    def test_proof_only_on_delivered_and_under_volunteer_prefix(self, demo):
        for d in demo.tables["deliveries"]:
            if d["status"] == "DELIVERED":
                assert rules.validate_proof_key(d["proof"]["s3_key"], d["volunteer_id"])
            else:
                assert d["proof"] is None

    def test_delivery_items_equal_allocation_lines(self, demo):
        allocation = demo.tables["allocations"][0]
        for d in demo.tables["deliveries"]:
            assert d["items"] == rules.build_items_from_allocation(allocation, d["request_id"], d["depot_id"])

    def test_every_allocation_pair_has_exactly_one_delivery(self, demo):
        pairs = {(l["request_id"], l["depot_id"]) for l in demo.tables["allocations"][0]["lines"]}
        got = [(d["request_id"], d["depot_id"]) for d in demo.tables["deliveries"]]
        assert sorted(got) == sorted(pairs)

    def test_delivered_quantities_come_from_delivered_deliveries(self, demo):
        delivered = {}
        for d in demo.tables["deliveries"]:
            if d["status"] == "DELIVERED":
                for i in d["items"]:
                    k = (d["request_id"], i["resource_type"])
                    delivered[k] = delivered.get(k, 0) + i["quantity"]
        for r in demo.tables["requests"]:
            for i in r["items"]:
                assert i["quantity_delivered"] == delivered.get((r["request_id"], i["resource_type"]), 0)

    def test_pickup_and_drop_match_depot_and_request(self, demo):
        depots, requests = by(depot_records(), "depot_id"), by(demo.tables["requests"], "request_id")
        for d in demo.tables["deliveries"]:
            assert d["pickup_location"] == {"lat": depots[d["depot_id"]]["lat"], "lng": depots[d["depot_id"]]["lng"]}
            loc = requests[d["request_id"]]["location"]
            assert d["drop_location"] == {"lat": loc["lat"], "lng": loc["lng"], "address": loc["address"]}

    def test_donations_equal_initial_stock(self, demo, default):
        donated = {}
        for don in demo.tables["donations"]:
            for i in don["items"]:
                donated[i["resource_type"]] = donated.get(i["resource_type"], 0) + i["quantity"]
        assert donated == analytics.inventory_totals(default.tables["inventory"])

    def test_audit_trail_is_ordered_and_complete(self, demo):
        audit = demo.tables["audit"]
        assert [a["audit_id"] for a in audit] == [f"AUD-{n:04d}" for n in range(1, len(audit) + 1)]
        times = [a["created_at"] for a in audit]
        assert times == sorted(times)
        actions = [a["action"] for a in audit]
        assert actions.count("DELIVERY_ASSIGNED") == 7 and actions.count("ALLOCATION_COMMITTED") == 1
        assert actions.count("REQUEST_CREATED") == 8 and actions.count("REQUEST_REJECTED") == 1
        steps = sum(len(d["status_history"]) - 1 for d in demo.tables["deliveries"])
        assert actions.count("DELIVERY_STATUS_CHANGED") == steps

    def test_analytics_on_the_demo_data(self, demo):
        t = demo.tables
        summary = analytics.summarize(t["requests"], t["deliveries"], t["inventory"])
        assert summary["requests"]["by_status"] == {"ALLOCATED": 2, "FULFILLED": 1, "PARTIALLY_FULFILLED": 2, "PENDING_VERIFICATION": 2, "REJECTED": 1}
        assert summary["deliveries"]["by_status"] == {"ACCEPTED": 1, "ASSIGNED": 1, "DELIVERED": 3, "IN_TRANSIT": 1, "PICKED_UP": 1}
        assert summary["fulfillment_rate"] == 0.4962            # 130 delivered / 262 requested (rejected excluded)
        assert summary["beneficiaries_total"] == 126
        rows = by(analytics.resource_breakdown(t["requests"], t["inventory"], t["donations"])["resources"], "resource_type")
        assert rows["BLANKETS"] == {"resource_type": "BLANKETS", "requested": 100, "allocated": 90, "delivered": 55, "available": 0, "donated": 90}

    def test_map_markers_on_the_demo_data(self, demo):
        t = demo.tables
        markers = map_handler.build_markers("NGO", "USR-3001", t["requests"], depot_records(), t["deliveries"])
        kinds = [m["kind"] for m in markers]
        assert (kinds.count("REQUEST"), kinds.count("DEPOT"), kinds.count("DELIVERY")) == (8, 3, 7)
        mine = map_handler.build_markers("VOLUNTEER", "USR-4001", t["requests"], depot_records(), t["deliveries"])
        assert [m["marker_id"] for m in mine if m["kind"] == "DELIVERY"] == ["DEL-0001", "DEL-0003", "DEL-0005", "DEL-0007"]

    def test_json_serialisable(self, demo):
        json.dumps(demo.tables)

