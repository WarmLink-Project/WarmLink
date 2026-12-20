"""Tests for scripts/e2e.py, run against the in-process fake stack (tests/fake_stack.py)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from operations import delivery_rules
from operations.tests.fake_stack import ACCESS_CODE, FakeStack

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "e2e.py"
spec = importlib.util.spec_from_file_location("e2e_script", SCRIPT)
e2e = importlib.util.module_from_spec(spec)
sys.modules["e2e_script"] = e2e      # dataclasses look the module up by name
spec.loader.exec_module(e2e)

ALL_IDS = [f"E2E-{n:02d}" for n in range(1, 18)]


@pytest.fixture
def stack_factory():
    started = []

    def make(**kw):
        s = FakeStack(**kw).start()
        started.append(s)
        return s
    yield make
    for s in started:
        s.stop()


def run(stack, tmp_path, *extra, code=ACCESS_CODE):
    out_file, lines = tmp_path / "out.json", []
    exit_code = e2e.main(["--base-url", stack.url, "--access-code", code, "--json", str(out_file), *extra], out=lines.append)
    data = json.loads(out_file.read_text()) if out_file.exists() else None
    return exit_code, data, lines


def statuses(data):
    return {r["case_id"]: r["status"] for r in data["results"]}


def detail(data, case_id):
    return next(r["detail"] for r in data["results"] if r["case_id"] == case_id)


# ======================================================================= a healthy stack

class TestHealthyStack:
    def test_default_run(self, stack_factory, tmp_path):
        code, data, _ = run(stack_factory(), tmp_path)
        s = statuses(data)
        assert code == 0 and data["fresh_seed"] is True
        assert list(s) == ALL_IDS
        assert s == {
            "E2E-01": "PARTIAL", "E2E-02": "PASS", "E2E-03": "PARTIAL", "E2E-04": "SKIP", "E2E-05": "PASS", "E2E-06": "PASS",
            "E2E-07": "PASS", "E2E-08": "PASS", "E2E-09": "SKIP", "E2E-10": "PASS", "E2E-11": "PASS", "E2E-12": "PASS",
            "E2E-13": "PASS", "E2E-14": "PASS", "E2E-15": "PASS", "E2E-16": "PASS", "E2E-17": "MANUAL"}, {k: detail(data, k) for k, v in s.items() if v == "FAIL"}

    def test_flags_unlock_04_and_09(self, stack_factory, tmp_path):
        stack = stack_factory(milp_available=False, bedrock_broken=True)
        code, data, _ = run(stack, tmp_path, "--milp-off", "--bedrock-broken")
        s = statuses(data)
        assert code == 0 and s["E2E-04"] == "PARTIAL" and s["E2E-09"] == "PASS"
        assert all(v != "FAIL" for v in s.values())

    def test_skip_reasons_explain_what_to_do(self, stack_factory, tmp_path):
        _, data, _ = run(stack_factory(), tmp_path)
        assert "--bedrock-broken" in detail(data, "E2E-04") and "--milp-off" in detail(data, "E2E-09")

    def test_only_filter(self, stack_factory, tmp_path):
        code, data, _ = run(stack_factory(), tmp_path, "--only", "E2E-02,E2E-15")
        assert code == 0 and statuses(data) == {"E2E-02": "PASS", "E2E-15": "PASS"}

    def test_dependent_cases_skip_cleanly_when_run_alone(self, stack_factory, tmp_path):
        _, data, _ = run(stack_factory(), tmp_path, "--only", "E2E-14,E2E-11")
        s = statuses(data)
        assert s["E2E-14"] == "SKIP" and s["E2E-11"] == "SKIP"

    def test_the_run_changes_the_stack_as_the_spec_describes(self, stack_factory, tmp_path):
        stack = stack_factory()
        run(stack, tmp_path)
        b = stack.b
        assert any(r["status"] == "FULFILLED" for r in b.requests.values())          # E2E-14
        assert any(d["status"] == "DELIVERED" and d["proof"] for d in b.deliveries.values())
        assert all(i["quantity_available"] >= 0 for i in b.inventory)                # E2E-12 never goes negative
        assert len(b.allocations) >= 2                                               # E2E-10 and E2E-12's winner

    def test_second_run_on_a_dirty_stack_skips_the_fresh_only_cases(self, stack_factory, tmp_path):
        stack = stack_factory()
        run(stack, tmp_path)
        _, data, lines = run(stack, tmp_path)
        s = statuses(data)
        assert data["fresh_seed"] is False
        assert s["E2E-08"] == "SKIP" and "seed_demo_data.py --reset" in detail(data, "E2E-08")
        assert any(l.startswith("NOTE: Stack is not in the fresh seed state") for l in lines)
        assert s["E2E-02"] == "PASS" and s["E2E-15"] == "PASS"

    def test_output_lines_and_summary(self, stack_factory, tmp_path):
        _, data, lines = run(stack_factory(), tmp_path)
        assert any(l.startswith("PASS     E2E-02") for l in lines)
        assert lines[-1].startswith("Summary: ") and "0 fail" in lines[-1]
        assert data["counts"]["MANUAL"] == 1 and data["counts"]["PASS"] == 12


# ======================================================================= the script catches real problems

class TestCatchesBugs:
    def test_skipping_a_delivery_step_is_caught(self, stack_factory, tmp_path, monkeypatch):
        monkeypatch.setattr(delivery_rules, "validate_transition", lambda current, new: None)
        code, data, _ = run(stack_factory(), tmp_path)
        s = statuses(data)
        assert code == 1 and s["E2E-13"] == "FAIL"
        assert "expected HTTP 409, got 200" in detail(data, "E2E-13")

    def test_missing_inventory_guard_is_caught(self, stack_factory, tmp_path):
        code, data, _ = run(stack_factory(broken_commit_checks=True), tmp_path)
        s = statuses(data)
        assert code == 1 and s["E2E-12"] == "FAIL"
        assert "expected one 201 and one 409" in detail(data, "E2E-12")

    def test_missing_proof_check_is_caught(self, stack_factory, tmp_path, monkeypatch):
        monkeypatch.setattr(delivery_rules, "proof_required", lambda status: False)
        _, data, _ = run(stack_factory(), tmp_path)
        assert statuses(data)["E2E-13"] == "FAIL" and "DELIVERED without proof" in detail(data, "E2E-13")

    def test_wrong_ownership_check_is_caught(self, stack_factory, tmp_path, monkeypatch):
        from operations import deliveries_handler
        original = deliveries_handler.get_delivery

        def leaky(event, context=None, deps=None):          # lets any volunteer read any delivery
            event = {**event, "test_caller": {"user_id": "USR-3001", "role": "NGO"}} if event.get("test_caller", {}).get("role") == "VOLUNTEER" else event
            return original(event, deps=deps)
        monkeypatch.setattr(deliveries_handler, "get_delivery", leaky)
        _, data, _ = run(stack_factory(), tmp_path)
        assert statuses(data)["E2E-16"] == "FAIL"

    def test_failing_cases_dont_abort_the_run(self, stack_factory, tmp_path, monkeypatch):
        monkeypatch.setattr(delivery_rules, "validate_transition", lambda current, new: None)
        _, data, _ = run(stack_factory(), tmp_path)
        assert statuses(data)["E2E-15"] == "PASS" and statuses(data)["E2E-16"] in ("PASS", "FAIL")


# ======================================================================= could-not-start paths and CLI

class TestCli:
    def test_unreachable_server_exits_2(self, tmp_path):
        lines = []
        assert e2e.main(["--base-url", "http://127.0.0.1:1", "--access-code", "x", "--timeout", "2"], out=lines.append) == 2
        assert "cannot reach the stack" in lines[0]

    def test_wrong_access_code_exits_2(self, stack_factory, tmp_path):
        code, data, lines = run(stack_factory(), tmp_path, code="wrong")
        assert code == 2 and data is None and "preflight failed" in lines[0]

    def test_missing_arguments_exit_2(self):
        lines = []
        assert e2e.main([], out=lines.append) == 2 and "--base-url" in lines[0]

    def test_unknown_case_id_exits_2(self, stack_factory):
        lines = []
        assert e2e.main(["--base-url", stack_factory().url, "--access-code", ACCESS_CODE, "--only", "E2E-99"], out=lines.append) == 2
        assert "E2E-99" in lines[0]

    def test_list_needs_no_server(self):
        lines = []
        assert e2e.main(["--list"], out=lines.append) == 0
        assert len(lines) == 17 and lines[0].startswith("E2E-01") and lines[-1].startswith("E2E-17")

    def test_access_code_from_environment(self, stack_factory, tmp_path, monkeypatch):
        monkeypatch.setenv("WARMLINK_ACCESS_CODE", ACCESS_CODE)
        lines = []
        assert e2e.main(["--base-url", stack_factory().url, "--only", "E2E-02"], out=lines.append) == 0

    def test_a_stack_that_is_not_warmlink_fails_cleanly(self, tmp_path):
        import http.server
        import threading

        class Teapot(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): self.send_response(418); self.end_headers()
            do_POST = do_GET
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Teapot)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            lines = []
            assert e2e.main(["--base-url", f"http://127.0.0.1:{srv.server_address[1]}", "--access-code", "x"], out=lines.append) == 2
        finally:
            srv.shutdown()
            srv.server_close()


# ======================================================================= helpers

def test_helpers():
    lines = e2e.commit_lines([{"request_id": "REQ-0001", "resource_type": "FOOD", "inventory_id": "INV-0007", "depot_id": "DEP-0001",
                               "quantity": 5, "priority_score": 70.5, "rank": 2}])
    assert lines == [{"request_id": "REQ-0001", "resource_type": "FOOD", "inventory_id": "INV-0007", "quantity": 5, "priority_score": 70.5, "explanation": None}]
    assert e2e.sums_by_inventory([{"inventory_id": "A", "quantity": 2}, {"inventory_id": "A", "quantity": 3}, {"inventory_id": "B", "quantity": 1}]) == {"A": 5, "B": 1}
    assert e2e.PNG.startswith(b"\x89PNG")
    with pytest.raises(e2e.Fail):
        e2e.expect(e2e.Resp(500, {"success": False, "error": {"code": "INTERNAL_ERROR"}}, "x"), 200, "demo")
    with pytest.raises(e2e.Fail, match="expected error code FORBIDDEN"):
        e2e.expect(e2e.Resp(403, {"success": False, "error": {"code": "NOT_FOUND", "message": "m"}}, "x"), 403, "demo", "FORBIDDEN")


def test_expect_rejects_a_broken_success_envelope():
    with pytest.raises(e2e.Fail, match="envelope"):
        e2e.expect(e2e.Resp(200, {"ok": True}, "x"), 200, "demo")
    with pytest.raises(e2e.Fail, match="envelope"):
        e2e.expect(e2e.Resp(400, {"error": "text"}, "x"), 400, "demo")
