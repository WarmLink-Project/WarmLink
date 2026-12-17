import pytest

from operations import map_handler as mh
from operations.tests.fakes import DONOR, NGO, REQUESTER, VOL1, VOL2, Backend, error_code, event, make_deps, parse

LOC = lambda lat, lng: {"lat": lat, "lng": lng, "address": "Somewhere 1", "area_label": "Somewhere"}  # noqa: E731

REQUESTS = [
    {"request_id": "REQ-0001", "requester_id": "USR-1001", "beneficiaries": 12, "severity": "HIGH", "status": "APPROVED", "location": LOC(28.6562, 77.2410), "description": "PRIVATE TEXT"},
    {"request_id": "REQ-0002", "requester_id": "USR-1002", "beneficiaries": 40, "severity": "CRITICAL", "status": "ALLOCATED", "location": LOC(28.67, 77.25)},
    {"request_id": "REQ-0003", "requester_id": "USR-1001", "beneficiaries": 8, "severity": "LOW", "status": "REJECTED", "location": LOC(None, None)},
]
DEPOTS = [{"depot_id": "DEP-0001", "name": "Connaught Place", "lat": 28.6315, "lng": 77.2167},
          {"depot_id": "DEP-0002", "name": "Rohini", "lat": 28.738, "lng": 77.0822}]
DELIVERIES = [
    {"delivery_id": "DEL-0001", "request_id": "REQ-0001", "volunteer_id": "USR-4001", "status": "IN_TRANSIT", "drop_location": {"lat": 28.6562, "lng": 77.2410, "address": "Old Delhi"}},
    {"delivery_id": "DEL-0002", "request_id": "REQ-0002", "volunteer_id": "USR-4002", "status": "ASSIGNED", "drop_location": {"lat": 28.67, "lng": 77.25, "address": "Yamuna Pushta"}},
]


def ids(markers):
    return [m["marker_id"] for m in markers]


def build(role, uid, filters=None):
    return mh.build_markers(role, uid, REQUESTS, DEPOTS, DELIVERIES, filters)


class TestBuildMarkers:
    def test_ngo_sees_everything_with_coordinates(self):
        # REQ-0003 has no coordinates and is left out, never guessed
        assert ids(build("NGO", "USR-3001")) == ["REQ-0001", "REQ-0002", "DEP-0001", "DEP-0002", "DEL-0001", "DEL-0002"]

    def test_requester_sees_own_requests_and_depots(self):
        assert ids(build("REQUESTER", "USR-1001")) == ["REQ-0001", "DEP-0001", "DEP-0002"]
        assert ids(build("REQUESTER", "USR-1002")) == ["REQ-0002", "DEP-0001", "DEP-0002"]
        assert ids(build("REQUESTER", "USR-1999")) == ["DEP-0001", "DEP-0002"]

    def test_volunteer_sees_own_deliveries_and_depots(self):
        assert ids(build("VOLUNTEER", "USR-4001")) == ["DEP-0001", "DEP-0002", "DEL-0001"]
        assert ids(build("VOLUNTEER", "USR-4002")) == ["DEP-0001", "DEP-0002", "DEL-0002"]

    def test_donor_sees_depots_only(self):
        assert ids(build("DONOR", "USR-2001")) == ["DEP-0001", "DEP-0002"]

    def test_unknown_role_sees_nothing(self):
        assert build("HACKER", "x") == []

    def test_marker_shape_matches_contract(self):
        m = {m["marker_id"]: m for m in build("NGO", "USR-3001")}
        assert m["REQ-0001"] == {"marker_id": "REQ-0001", "kind": "REQUEST", "lat": 28.6562, "lng": 77.241, "label": "12 people, HIGH",
                                 "severity": "HIGH", "status": "APPROVED", "ref_id": "REQ-0001"}
        assert m["DEP-0001"] == {"marker_id": "DEP-0001", "kind": "DEPOT", "lat": 28.6315, "lng": 77.2167, "label": "Connaught Place depot",
                                 "severity": None, "status": None, "ref_id": "DEP-0001"}
        assert m["DEL-0001"] == {"marker_id": "DEL-0001", "kind": "DELIVERY", "lat": 28.6562, "lng": 77.241, "label": "Delivery to Old Delhi",
                                 "severity": "HIGH", "status": "IN_TRANSIT", "ref_id": "DEL-0001"}

    def test_no_personal_data_leaks(self):
        text = str(build("NGO", "USR-3001"))
        for secret in ("PRIVATE TEXT", "USR-1001", "USR-4001", "requester_id", "description"):
            assert secret not in text

    def test_volunteer_gets_no_request_markers_even_though_severity_is_looked_up(self):
        kinds = {m["kind"] for m in build("VOLUNTEER", "USR-4001")}
        assert kinds == {"DEPOT", "DELIVERY"}

    @pytest.mark.parametrize("bad", [(None, 77.0), (28.0, None), (float("nan"), 77.0), (91, 0), (0, 181), ("28", "77"), (True, 1)])
    def test_invalid_coordinates_are_skipped(self, bad):
        requests = [{**REQUESTS[0], "location": LOC(*bad)}]
        assert mh.build_markers("NGO", "USR-3001", requests, [], [], None) == []

    def test_filters(self):
        assert ids(build("NGO", "USR-3001", {"kind": "DEPOT"})) == ["DEP-0001", "DEP-0002"]
        assert ids(build("NGO", "USR-3001", {"severity": "HIGH"})) == ["REQ-0001", "DEL-0001"]
        assert ids(build("NGO", "USR-3001", {"status": "ASSIGNED"})) == ["DEL-0002"]
        assert ids(build("NGO", "USR-3001", {"kind": "REQUEST", "status": "APPROVED"})) == ["REQ-0001"]
        assert build("NGO", "USR-3001", {"kind": "DELIVERY", "severity": "LOW"}) == []

    def test_empty_inputs(self):
        assert mh.build_markers("NGO", "USR-3001", [], [], [], None) == []


class TestHandler:
    @pytest.fixture
    def deps(self):
        b = Backend()
        b.requests = {r["request_id"]: r for r in REQUESTS}
        b.depots = {d["depot_id"]: d for d in DEPOTS}
        b.deliveries = {d["delivery_id"]: d for d in DELIVERIES}
        return make_deps(b)

    def get(self, deps, caller, query=None):
        return mh.get_markers(event(caller, query=query), deps=deps)

    def test_ngo(self, deps):
        status, body = parse(self.get(deps, NGO))
        assert status == 200 and body["success"] is True
        assert ids(body["data"]["markers"]) == ["REQ-0001", "REQ-0002", "DEP-0001", "DEP-0002", "DEL-0001", "DEL-0002"]

    def test_each_role_gets_its_own_view(self, deps):
        assert ids(parse(self.get(deps, REQUESTER))[1]["data"]["markers"]) == ["REQ-0001", "DEP-0001", "DEP-0002"]
        assert ids(parse(self.get(deps, VOL1))[1]["data"]["markers"]) == ["DEP-0001", "DEP-0002", "DEL-0001"]
        assert ids(parse(self.get(deps, VOL2))[1]["data"]["markers"]) == ["DEP-0001", "DEP-0002", "DEL-0002"]
        assert ids(parse(self.get(deps, DONOR))[1]["data"]["markers"]) == ["DEP-0001", "DEP-0002"]

    def test_query_filters(self, deps):
        data = parse(self.get(deps, NGO, {"kind": "REQUEST", "severity": "CRITICAL"}))[1]["data"]
        assert ids(data["markers"]) == ["REQ-0002"]

    @pytest.mark.parametrize("query", [{"kind": "BOAT"}, {"severity": "EXTREME"}, {"status": "LOST"}])
    def test_bad_query(self, deps, query):
        resp = self.get(deps, NGO, query)
        assert parse(resp)[0] == 400 and error_code(resp) == "VALIDATION_ERROR"

    def test_empty_database_gives_empty_list(self):
        b = Backend()
        b.requests, b.depots = {}, {}
        assert parse(self.get(make_deps(b), NGO))[1]["data"] == {"markers": []}

    def test_unauthenticated(self, deps):
        assert parse(self.get(deps, None))[0] == 401
