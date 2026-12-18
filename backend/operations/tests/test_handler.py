"""Tests for the central Lambda router (operations/handler.py)."""
import base64
import json

import pytest

from operations import handler as router
from operations.tests.fakes import KEY1, NEW_BODY, NGO, REQUESTER, VOL1, VOL2, Backend, error_code, make_deps, parse

P = "/api/v1"


@pytest.fixture
def b():
    return Backend()


@pytest.fixture
def deps(b):
    return make_deps(b)


def rest(method, path, caller=None, body=None, key=None, query=None, params=None, b64=False):
    """REST API (payload v1) event."""
    e = {"httpMethod": method, "path": path, "resource": path, "headers": {}, "queryStringParameters": query,
         "pathParameters": params, "body": None}
    if caller:
        e["test_caller"] = caller
    if key:
        e["headers"]["Idempotency-Key"] = key
    if body is not None:
        raw = json.dumps(body)
        e["body"] = base64.b64encode(raw.encode()).decode() if b64 else raw
        e["isBase64Encoded"] = b64
    return e


def http_api(method, path, stage="", **kw):
    """HTTP API (payload v2) event, built from the same pieces."""
    e = rest(method, path, **kw)
    for k in ("httpMethod", "path", "resource"):
        e.pop(k)
    e["headers"] = {k.lower(): v for k, v in e["headers"].items()}
    e["rawPath"] = stage + path
    e["requestContext"] = {"http": {"method": method, "path": stage + path}}
    return e


def call(event, deps):
    return router.handler(event, None, deps=deps)


def create_delivery(deps):
    status, body = parse(call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY, KEY1), deps))
    assert status == 201
    return body["data"]["delivery_id"]


# ======================================================================= each endpoint reaches the right function

class TestRouting:
    def test_post_deliveries(self, deps):
        status, body = parse(call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY, KEY1), deps))
        assert status == 201 and body["data"]["status"] == "ASSIGNED"

    def test_get_deliveries(self, deps):
        create_delivery(deps)
        status, body = parse(call(rest("GET", f"{P}/deliveries", NGO), deps))
        assert status == 200 and len(body["data"]["items"]) == 1

    def test_get_one_delivery_uses_the_path_id(self, deps):
        did = create_delivery(deps)
        status, body = parse(call(rest("GET", f"{P}/deliveries/{did}", NGO), deps))
        assert status == 200 and body["data"]["delivery_id"] == did

    def test_unknown_delivery_id_is_not_found(self, deps):
        assert error_code(call(rest("GET", f"{P}/deliveries/DEL-9999", NGO), deps)) == "NOT_FOUND"

    def test_patch_status(self, deps):
        did = create_delivery(deps)
        status, body = parse(call(rest("PATCH", f"{P}/deliveries/{did}/status", VOL1, {"status": "ACCEPTED"}), deps))
        assert status == 200 and body["data"]["status"] == "ACCEPTED"

    def test_analytics_summary(self, deps):
        status, body = parse(call(rest("GET", f"{P}/analytics/summary", NGO), deps))
        assert status == 200 and "requests" in body["data"]

    def test_analytics_resources(self, deps):
        status, body = parse(call(rest("GET", f"{P}/analytics/resources", NGO), deps))
        assert status == 200 and [r["resource_type"] for r in body["data"]["resources"]] == ["BLANKETS", "WINTER_CLOTHES", "FOOD"]

    def test_map_markers_with_query(self, deps):
        status, body = parse(call(rest("GET", f"{P}/map/markers", NGO, query={"kind": "DEPOT"}), deps))
        assert status == 200 and {m["kind"] for m in body["data"]["markers"]} == {"DEPOT"}

    def test_each_route_calls_its_function(self, deps, monkeypatch):
        """Every route is dispatched to exactly the function the spec names, with the path id filled in."""
        seen = []
        for module, names in (("deliveries_handler", ("create_delivery", "list_deliveries", "get_delivery", "update_delivery_status")),
                              ("analytics_handler", ("get_summary", "get_resources")), ("map_handler", ("get_markers",))):
            for name in names:
                monkeypatch.setattr(router._MODULES[module], name,
                                    lambda event, context=None, deps=None, _n=name: seen.append((_n, event["pathParameters"])) or {"statusCode": 200, "body": "{}"})
        cases = [("POST", "/deliveries", "create_delivery", None), ("GET", "/deliveries", "list_deliveries", None),
                 ("GET", "/deliveries/DEL-0007", "get_delivery", {"id": "DEL-0007"}),
                 ("PATCH", "/deliveries/DEL-0007/status", "update_delivery_status", {"id": "DEL-0007"}),
                 ("GET", "/analytics/summary", "get_summary", None), ("GET", "/analytics/resources", "get_resources", None),
                 ("GET", "/map/markers", "get_markers", None)]
        for method, path, name, params in cases:
            seen.clear()
            call(rest(method, P + path), deps)
            assert seen == [(name, params)], (method, path)


# ======================================================================= unsupported routes and methods

class TestNotFound:
    @pytest.mark.parametrize("method,path", [
        ("GET", f"{P}/nothing"), ("GET", f"{P}/deliveries/DEL-0001/status"), ("POST", f"{P}/deliveries/DEL-0001"),
        ("DELETE", f"{P}/deliveries/DEL-0001"), ("PUT", f"{P}/deliveries"), ("POST", f"{P}/analytics/summary"),
        ("PATCH", f"{P}/map/markers"), ("GET", f"{P}/deliveries/DEL-0001/status/extra"), ("GET", "/deliveries"),
        ("GET", "/api/v2/deliveries"), ("GET", ""), ("", f"{P}/deliveries"),
    ])
    def test_unsupported_route_or_method_gives_404_envelope(self, deps, method, path):
        status, body = parse(call(rest(method, path, NGO), deps))
        assert status == 404 and body["success"] is False and body["error"]["code"] == "NOT_FOUND"

    def test_404_message_names_the_route(self, deps):
        _, body = parse(call(rest("DELETE", f"{P}/deliveries/DEL-0001", NGO), deps))
        assert "DELETE /deliveries/DEL-0001" in body["error"]["message"]

    def test_404_does_not_run_any_endpoint_or_need_a_caller(self, deps):
        assert parse(call(rest("GET", f"{P}/nope"), deps))[0] == 404


# ======================================================================= event formats

class TestEventFormats:
    def test_http_api_v2_event(self, deps):
        did = create_delivery(deps)
        status, body = parse(call(http_api("GET", f"{P}/deliveries/{did}", caller=NGO), deps))
        assert status == 200 and body["data"]["delivery_id"] == did

    def test_http_api_v2_post_with_lowercase_idempotency_header(self, deps):
        status, body = parse(call(http_api("POST", f"{P}/deliveries", caller=NGO, body=NEW_BODY, key=KEY1), deps))
        assert status == 201

    def test_stage_prefix_is_ignored(self, deps):
        did = create_delivery(deps)
        assert parse(call(http_api("GET", f"{P}/deliveries/{did}", stage="/dev", caller=NGO), deps))[0] == 200
        assert parse(call(rest("GET", f"/dev{P}/analytics/summary", NGO), deps))[0] == 200

    def test_trailing_slash(self, deps):
        assert parse(call(rest("GET", f"{P}/deliveries/", NGO), deps))[0] == 200

    def test_method_is_case_insensitive(self, deps):
        assert parse(call(rest("get", f"{P}/analytics/summary", NGO), deps))[0] == 200

    def test_gateway_path_parameters_are_respected(self, deps):
        did = create_delivery(deps)
        status, body = parse(call(rest("GET", f"{P}/deliveries/{did}", NGO, params={"id": did}), deps))
        assert status == 200 and body["data"]["delivery_id"] == did

    def test_base64_body_is_decoded(self, deps):
        assert parse(call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY, KEY1, b64=True), deps))[0] == 201

    def test_original_event_is_not_mutated(self, deps):
        did = create_delivery(deps)
        e = rest("GET", f"{P}/deliveries/{did}", NGO)
        call(e, deps)
        assert e["pathParameters"] is None


# ======================================================================= existing behaviour is preserved through the router

class TestPreserved:
    def test_missing_caller_is_unauthenticated(self, deps):
        assert error_code(call(rest("GET", f"{P}/deliveries"), deps)) == "UNAUTHENTICATED"

    def test_requester_cannot_create_delivery(self, deps):
        assert error_code(call(rest("POST", f"{P}/deliveries", REQUESTER, NEW_BODY, KEY1), deps)) == "FORBIDDEN"

    def test_idempotency_key_required(self, deps):
        assert error_code(call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY), deps)) == "IDEMPOTENCY_KEY_REQUIRED"

    def test_idempotent_replay(self, deps, b):
        first = call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY, KEY1), deps)
        second = call(rest("POST", f"{P}/deliveries", NGO, NEW_BODY, KEY1), deps)
        assert parse(first)[1]["data"] == parse(second)[1]["data"] and len(b.deliveries) == 1

    def test_other_volunteer_is_forbidden(self, deps):
        did = create_delivery(deps)
        assert error_code(call(rest("PATCH", f"{P}/deliveries/{did}/status", VOL2, {"status": "ACCEPTED"}), deps)) == "FORBIDDEN"
        assert error_code(call(rest("GET", f"{P}/deliveries/{did}", VOL2), deps)) == "FORBIDDEN"

    def test_skipping_a_step_is_rejected(self, deps):
        did = create_delivery(deps)
        assert error_code(call(rest("PATCH", f"{P}/deliveries/{did}/status", VOL1, {"status": "IN_TRANSIT"}), deps)) == "INVALID_TRANSITION"

    def test_bad_delivery_id_is_a_validation_error(self, deps):
        assert error_code(call(rest("GET", f"{P}/deliveries/not-an-id", NGO), deps)) == "VALIDATION_ERROR"

    def test_analytics_role_check(self, deps):
        assert error_code(call(rest("GET", f"{P}/analytics/summary", VOL1), deps)) == "FORBIDDEN"

    def test_invalid_json_body(self, deps):
        e = rest("POST", f"{P}/deliveries", NGO, key=KEY1)
        e["body"] = "{not json"
        assert error_code(call(e, deps)) == "VALIDATION_ERROR"


# ======================================================================= Lambda signature

def test_lambda_signature_without_deps_needs_p2_wiring():
    """Lambda calls handler(event, context). Until P2 wires default_deps(), that is a clear NotImplementedError."""
    with pytest.raises(NotImplementedError, match="default_deps"):
        router.handler({"httpMethod": "GET", "path": f"{P}/deliveries"}, None)


def test_default_deps_is_used_when_wired(monkeypatch, deps):
    monkeypatch.setattr(router, "default_deps", lambda: deps)
    status, _ = parse(router.handler(rest("GET", f"{P}/analytics/summary", NGO)))
    assert status == 200
