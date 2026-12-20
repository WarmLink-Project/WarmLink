#!/usr/bin/env python3
"""WarmLink end-to-end acceptance script (architecture section 15, E2E-01..17). Owner: Maps-Ops.

Runs the API-level checks against a deployed stack (or any server speaking the same API) and prints one line per case.
Standard library only.

    python scripts/e2e.py --base-url https://abc123.execute-api.ap-south-1.amazonaws.com/dev --access-code <demo code>

Statuses
  PASS     fully automated check passed
  PARTIAL  the API part passed; the rest of the case is a UI check to do by hand (see docs in README)
  FAIL     the stack did not behave as the spec says (details printed)
  SKIP     cannot run right now (reason printed): missing prerequisite, or the stack must be broken on purpose first
  MANUAL   UI-only case, nothing to automate over HTTP
Exit code: 0 no FAIL, 1 at least one FAIL, 2 could not start (unreachable, bad access code, bad arguments).

IMPORTANT: the cases write data (requests, allocations, deliveries, a donation). Start from a fresh seed
(`python scripts/seed_demo_data.py --reset --yes`) before every full run. E2E-08 and E2E-09 need that state and are
skipped when the stack is not fresh.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

API_PREFIX = "/api/v1"
# 1x1 transparent PNG used for evidence and proof uploads.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

ACCOUNTS = {"REQUESTER": "USR-1001", "REQUESTER2": "USR-1002", "DONOR": "USR-2001", "NGO": "USR-3001", "VOL1": "USR-4001", "VOL2": "USR-4002"}
ROLE_OF = {"REQUESTER": "REQUESTER", "REQUESTER2": "REQUESTER", "DONOR": "DONOR", "NGO": "NGO", "VOL1": "VOLUNTEER", "VOL2": "VOLUNTEER"}
SEED_REQUEST_STATUS = {
    "REQ-0001": "APPROVED", "REQ-0002": "APPROVED", "REQ-0003": "APPROVED", "REQ-0004": "APPROVED",
    "REQ-0005": "PENDING_VERIFICATION", "REQ-0006": "PENDING_VERIFICATION", "REQ-0007": "REJECTED", "REQ-0008": "APPROVED",
}
SEED_TOTALS = {"BLANKETS": 90, "WINTER_CLOTHES": 50, "FOOD": 130}
SIMULATE_KEYS = {"solver_used", "fallback_used", "fallback_reason", "objective_value", "allocations", "request_scores", "unmet", "remaining_inventory"}
FALLBACK_REASONS = {"MILP_IMPORT_ERROR", "MILP_TIMEOUT", "MILP_INFEASIBLE", "MILP_VALIDATION_FAILED"}
NEXT = {"ASSIGNED": "ACCEPTED", "ACCEPTED": "PICKED_UP", "PICKED_UP": "IN_TRANSIT", "IN_TRANSIT": "DELIVERED"}


# ============================================================================ outcomes

class Fail(Exception): ...
class Skip(Exception): ...
class Partial(Exception): ...
class Manual(Exception): ...
class NetworkProblem(Exception): ...


def need(cond, message: str) -> None:
    if not cond:
        raise Fail(message)


@dataclass
class Resp:
    status: int
    body: Optional[dict]
    text: str

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    @property
    def code(self) -> Optional[str]:
        return ((self.body or {}).get("error") or {}).get("code")

    @property
    def data(self):
        return (self.body or {}).get("data")

    def short(self) -> str:
        return self.text[:240].replace("\n", " ")


def expect(resp: Resp, status: int, what: str, code: Optional[str] = None):
    """Checks HTTP status and the section 7.1 envelope. Returns `data` for success responses."""
    need(resp.status == status, f"{what}: expected HTTP {status}, got {resp.status} {resp.short()}")
    body = resp.body
    need(isinstance(body, dict), f"{what}: response is not a JSON object: {resp.short()}")
    if status < 400:
        need(body.get("success") is True and "data" in body, f"{what}: success envelope missing success/data: {resp.short()}")
        return body["data"]
    need(body.get("success") is False and isinstance(body.get("error"), dict), f"{what}: error envelope missing: {resp.short()}")
    if code:
        need(resp.code == code, f"{what}: expected error code {code}, got {resp.code} ({body['error'].get('message')})")
    return None


# ============================================================================ HTTP client

class Client:
    def __init__(self, base_url: str, timeout: float = 60.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    def call(self, method: str, path: str, token: Optional[str] = None, body=None, key: Optional[str] = None,
             query: Optional[dict] = None, absolute_url: Optional[str] = None, raw: Optional[bytes] = None,
             content_type: str = "application/json") -> Resp:
        url = absolute_url or self.base + API_PREFIX + path
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
        headers = {}
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
        if data is not None:
            headers["Content-Type"] = content_type
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if key:
            headers["Idempotency-Key"] = key
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, text = r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            status, text = err.code, err.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise NetworkProblem(f"{method} {url}: {err}") from None
        try:
            parsed = json.loads(text) if text else None
        except ValueError:
            parsed = None
        return Resp(status, parsed if isinstance(parsed, dict) else None, text)

    def post_multipart(self, url: str, fields: dict, filename: str, content_type: str, payload: bytes) -> Resp:
        """S3 presigned POST: every field first, the file part last."""
        boundary = "----warmlink" + uuid.uuid4().hex
        parts = []
        for name, value in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                      f'Content-Type: {content_type}\r\n\r\n').encode() + payload + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        return self.call("POST", "", absolute_url=url, raw=b"".join(parts), content_type=f"multipart/form-data; boundary={boundary}")


# ============================================================================ shared context and helpers

class Ctx:
    def __init__(self, client: Client, access_code: str, milp_off: bool = False, bedrock_broken: bool = False):
        self.client, self.access_code = client, access_code
        self.milp_off, self.bedrock_broken = milp_off, bedrock_broken
        self.tokens: dict[str, str] = {}
        self.state: dict = {}
        self.fresh = False

    def login(self, who: str, code: Optional[str] = None) -> Resp:
        return self.client.call("POST", "/auth/demo-login", body={"account_id": ACCOUNTS[who], "access_code": code or self.access_code})

    def token(self, who: str) -> str:
        if who not in self.tokens:
            data = expect(self.login(who), 200, f"demo-login as {who}")
            need(isinstance(data.get("token"), str) and data["token"], f"demo-login as {who}: no token in response")
            self.tokens[who] = data["token"]
        return self.tokens[who]

    def call(self, who: str, method: str, path: str, **kw) -> Resp:
        return self.client.call(method, path, token=self.token(who), **kw)

    def get_all_requests(self) -> list:
        return expect(self.call("NGO", "GET", "/requests", query={"limit": 100}), 200, "GET /requests")["items"]

    def inventory(self) -> dict:
        data = expect(self.call("NGO", "GET", "/inventory"), 200, "GET /inventory")
        return {i["inventory_id"]: i for i in data["items"]}

    def summary(self) -> dict:
        return expect(self.call("NGO", "GET", "/analytics/summary"), 200, "GET /analytics/summary")

    def new_request(self, who: str = "REQUESTER", resource: str = "FOOD", quantity: int = 1, severity: str = "LOW", key: Optional[str] = None):
        body = request_body(resource, quantity, severity)
        return self.call(who, "POST", "/requests", body=body, key=key or str(uuid.uuid4())), body

    def create_request(self, **kw) -> dict:
        resp, _ = self.new_request(**kw)
        return expect(resp, 201, "POST /requests")

    def approve(self, request_id: str, version: int = 1) -> Resp:
        return self.call("NGO", "PATCH", f"/requests/{request_id}/verification",
                         body={"decision": "APPROVE", "reason": "E2E verification", "version": version})

    def upload_png(self, who: str, purpose: str) -> str:
        presign = expect(self.call(who, "POST", "/uploads/presign", body={"purpose": purpose, "content_type": "image/png", "file_name": "e2e.png"}),
                         200, "POST /uploads/presign")
        for field_name in ("upload_url", "fields", "s3_key"):
            need(field_name in presign, f"presign response is missing {field_name}")
        up = self.client.post_multipart(presign["upload_url"], presign["fields"], "e2e.png", "image/png", PNG)
        need(200 <= up.status < 300, f"S3 upload failed with HTTP {up.status}: {up.short()}")
        return presign["s3_key"]


def request_body(resource: str, quantity: int, severity: str) -> dict:
    return {
        "description": "E2E test request (automated, safe to ignore)", "language": "en",
        "location": {"lat": 28.6315, "lng": 77.2167, "address": "E2E test address", "area_label": "E2E"},
        "beneficiaries": 2, "vulnerable_groups": [], "severity": severity,
        "items": [{"resource_type": resource, "quantity_requested": quantity}], "image_keys": [], "ai_extraction": None,
    }


def sums_by_inventory(lines) -> dict:
    out: dict = {}
    for l in lines:
        out[l["inventory_id"]] = out.get(l["inventory_id"], 0) + l["quantity"]
    return out


def commit_lines(plan_allocations) -> list:
    """Commit body lines (section 7.8) from simulate output (section 8.4): drop rank and depot_id, add explanation."""
    return [{"request_id": a["request_id"], "resource_type": a["resource_type"], "inventory_id": a["inventory_id"],
             "quantity": a["quantity"], "priority_score": a["priority_score"], "explanation": None} for a in plan_allocations]


def commit(ctx: Ctx, lines: list, key: Optional[str] = None) -> Resp:
    return ctx.call("NGO", "POST", "/allocations/commit", key=key or str(uuid.uuid4()),
                    body={"solver_used": "GREEDY", "fallback_used": False, "lines": lines})


# ============================================================================ the cases

CASES: list[tuple[str, str, Callable[[Ctx], None]]] = []


def case(case_id: str, title: str):
    def deco(fn):
        CASES.append((case_id, title, fn))
        return fn
    return deco


@case("E2E-01", "Log in as each of the 4 roles")
def e2e_01(ctx: Ctx):
    for who in ("REQUESTER", "DONOR", "NGO", "VOL1"):
        data = expect(ctx.login(who), 200, f"demo-login {who}")
        need(data.get("user", {}).get("role") == ROLE_OF[who], f"{who}: user.role is {data.get('user', {}).get('role')}, expected {ROLE_OF[who]}")
        need(data.get("expires_in", 0) > 0, f"{who}: expires_in missing")
        me = expect(ctx.call(who, "GET", "/auth/me"), 200, f"GET /auth/me as {who}")
        need(me["user"]["user_id"] == ACCOUNTS[who] and me["user"]["role"] == ROLE_OF[who], f"{who}: /auth/me returned the wrong user")
    expect(ctx.login("NGO", code="definitely-wrong"), 401, "login with a wrong access code", "UNAUTHENTICATED")
    expect(ctx.client.call("GET", "/auth/me"), 401, "GET /auth/me without a token", "UNAUTHENTICATED")
    raise Partial("API login for all 4 roles verified; correct dashboards and redirects are a manual UI check")


@case("E2E-02", "REQUESTER calling NGO-only endpoints gets 403 FORBIDDEN")
def e2e_02(ctx: Ctx):
    for method, path in (("GET", "/allocations"), ("GET", "/audit"), ("GET", "/deliveries"), ("GET", "/analytics/summary")):
        expect(ctx.call("REQUESTER", method, path), 403, f"{method} {path} as REQUESTER", "FORBIDDEN")


@case("E2E-03", "Upload an image via presign, then /ai/extract with its key")
def e2e_03(ctx: Ctx):
    key = ctx.upload_png("REQUESTER", "REQUEST_EVIDENCE")
    need(key.startswith("evidence/USR-1001/"), f"evidence key should sit under evidence/USR-1001/, got {key}")
    data = expect(ctx.call("REQUESTER", "POST", "/ai/extract", body={
        "description": "Family of five on a rooftop with two small children and no blankets", "language": "en", "image_keys": [key]}),
        200, "POST /ai/extract")
    need(data.get("source") in ("BEDROCK", "FALLBACK", "MOCK"), f"source must be BEDROCK, FALLBACK or MOCK, got {data.get('source')}")
    ex = data.get("extraction") or {}
    need(ex.get("beneficiaries") is None or isinstance(ex["beneficiaries"], int), "extraction.beneficiaries must be an integer or null")
    need(isinstance(ex.get("items"), list), "extraction.items must be a list")
    for item in ex["items"]:
        need(item.get("resource_type") in SEED_TOTALS and isinstance(item.get("quantity"), int), f"bad extraction item {item}")
    need(ex.get("severity") in ("LOW", "MEDIUM", "HIGH", "CRITICAL"), f"bad severity {ex.get('severity')}")
    need(isinstance(ex.get("confidence"), (int, float)) and 0 <= ex["confidence"] <= 1, "confidence must be between 0 and 1")
    need(isinstance(ex.get("requires_human_verification"), bool), "requires_human_verification must be boolean")
    need(isinstance(ex.get("summary"), str), "summary must be a string")
    raise Partial(f"API part passed (source={data['source']}); form pre-fill and editing are a manual UI check")


@case("E2E-04", "Bedrock failure gives HTTP 200 with source FALLBACK")
def e2e_04(ctx: Ctx):
    if not ctx.bedrock_broken:
        raise Skip("needs Bedrock broken on purpose: set an invalid BEDROCK_MODEL_ID on the Ai Lambda, then re-run with --bedrock-broken")
    data = expect(ctx.call("REQUESTER", "POST", "/ai/extract", body={
        "description": "Family of five on a rooftop with no blankets", "language": "en", "image_keys": []}), 200, "POST /ai/extract (Bedrock broken)")
    need(data.get("source") == "FALLBACK", f"expected source FALLBACK, got {data.get('source')}")
    ex = data["extraction"]
    need(ex.get("beneficiaries") is None and ex.get("items") == [] and ex.get("severity") == "MEDIUM"
         and ex.get("confidence") == 0 and ex.get("requires_human_verification") is True,
         f"fallback extraction must be beneficiaries null, items [], severity MEDIUM, confidence 0, human verification true; got {ex}")
    ctx.create_request()   # the form must still be submittable
    raise Partial("API part passed and a request could still be submitted; that the form stays usable is a manual UI check")


@case("E2E-05", "Same Idempotency-Key twice creates one request")
def e2e_05(ctx: Ctx):
    before = {r["request_id"] for r in expect(ctx.call("REQUESTER", "GET", "/requests", query={"limit": 100}), 200, "GET /requests")["items"]}
    key = str(uuid.uuid4())
    first, body = ctx.new_request(key=key)
    a = expect(first, 201, "first POST /requests")
    need(a["status"] == "PENDING_VERIFICATION" and a["version"] == 1, f"new request must be PENDING_VERIFICATION version 1, got {a['status']} v{a['version']}")
    second = ctx.call("REQUESTER", "POST", "/requests", body=body, key=key)
    b = expect(second, 201, "repeat POST /requests with the same key")
    need(a["request_id"] == b["request_id"], f"repeat returned a different request_id ({a['request_id']} vs {b['request_id']})")
    after = [r["request_id"] for r in expect(ctx.call("REQUESTER", "GET", "/requests", query={"limit": 100}), 200, "GET /requests")["items"]]
    need(after.count(a["request_id"]) == 1 and len(set(after) - before) == 1, f"expected exactly one new request, found {len(set(after) - before)}")
    different = ctx.call("REQUESTER", "POST", "/requests", body={**body, "beneficiaries": 3}, key=key)
    expect(different, 400, "same key with a different payload", "VALIDATION_ERROR")
    ctx.state["e2e_request"] = a["request_id"]


@case("E2E-06", "NGO approves a pending request; stale version gives STALE_VERSION")
def e2e_06(ctx: Ctx):
    rid = ctx.state.get("e2e_request") or ctx.create_request()["request_id"]
    data = expect(ctx.approve(rid, version=1), 200, "approve")
    need(data["status"] == "APPROVED", f"status should be APPROVED, got {data['status']}")
    need(bool(data.get("approved_at")), "approved_at must be set")
    audit = expect(ctx.call("NGO", "GET", "/audit", query={"entity_id": rid}), 200, "GET /audit")["items"]
    need(any(e.get("action") == "REQUEST_APPROVED" and e.get("entity_id") == rid for e in audit), f"no REQUEST_APPROVED audit event for {rid}")
    other = ctx.create_request()["request_id"]
    expect(ctx.approve(other, version=99), 409, "approve with a stale version", "STALE_VERSION")
    still = expect(ctx.call("NGO", "GET", f"/requests/{other}"), 200, "GET /requests/{id}")
    need(still["status"] == "PENDING_VERIFICATION", "a stale-version attempt must not change the request")


@case("E2E-07", "NGO rejects without a reason gives 400")
def e2e_07(ctx: Ctx):
    rid = ctx.create_request()["request_id"]
    path = f"/requests/{rid}/verification"
    expect(ctx.call("NGO", "PATCH", path, body={"decision": "REJECT", "version": 1}), 400, "reject without reason", "VALIDATION_ERROR")
    expect(ctx.call("NGO", "PATCH", path, body={"decision": "REJECT", "reason": "ab", "version": 1}), 400, "reject with a 2-character reason", "VALIDATION_ERROR")
    still = expect(ctx.call("NGO", "GET", f"/requests/{rid}"), 200, "GET /requests/{id}")
    need(still["status"] == "PENDING_VERIFICATION", "a rejected-for-validation attempt must not change the request")


@case("E2E-08", "Simulate with the seed data (HYBRID): valid, REQ-0002 first, some unmet, inventory unchanged")
def e2e_08(ctx: Ctx):
    if not ctx.fresh:
        raise Skip("stack is not in the fresh seed state; run: python scripts/seed_demo_data.py --reset --yes")
    before = ctx.inventory()
    data = expect(ctx.call("NGO", "POST", "/allocations/simulate", body={"solver_mode": "HYBRID"}), 200, "POST /allocations/simulate")
    missing = SIMULATE_KEYS - set(data)
    need(not missing, f"simulate output is missing keys: {sorted(missing)}")
    need(data["solver_used"] in ("GREEDY", "MILP"), f"bad solver_used {data['solver_used']}")
    scores = sorted(data["request_scores"], key=lambda s: s["rank"])
    need(scores and scores[0]["request_id"] == "REQ-0002" and scores[0]["rank"] == 1,
         f"REQ-0002 must be ranked first, got {scores[0]['request_id'] if scores else 'no scores'}")
    need(len(data["unmet"]) > 0, "expected some unmet rows (blanket and clothes demand exceed stock)")
    used = sums_by_inventory(data["allocations"])
    for inv_id, qty in used.items():
        need(qty <= before[inv_id]["quantity_available"], f"{inv_id}: allocated {qty} but only {before[inv_id]['quantity_available']} in stock")
    need(all(isinstance(a["quantity"], int) and a["quantity"] >= 1 for a in data["allocations"]), "allocation quantities must be integers >= 1")
    after = ctx.inventory()
    need({k: v["quantity_available"] for k, v in before.items()} == {k: v["quantity_available"] for k, v in after.items()},
         "inventory changed after simulate; simulate must never write")
    ctx.state["plan"] = data


@case("E2E-09", "Simulate with MILP unavailable falls back to GREEDY")
def e2e_09(ctx: Ctx):
    if not ctx.milp_off:
        raise Skip("needs MILP disabled on the stack (see the allocation README), then re-run with --milp-off")
    if not ctx.fresh:
        raise Skip("stack is not in the fresh seed state; run: python scripts/seed_demo_data.py --reset --yes")
    before = ctx.inventory()
    data = expect(ctx.call("NGO", "POST", "/allocations/simulate", body={"solver_mode": "MILP"}), 200, "POST /allocations/simulate (MILP)")
    need(data["solver_used"] == "GREEDY" and data["fallback_used"] is True, f"expected GREEDY with fallback_used true, got {data['solver_used']}/{data['fallback_used']}")
    need(data["fallback_reason"] in FALLBACK_REASONS, f"fallback_reason must be one of {sorted(FALLBACK_REASONS)}, got {data['fallback_reason']}")
    after = ctx.inventory()
    need({k: v["quantity_available"] for k, v in before.items()} == {k: v["quantity_available"] for k, v in after.items()}, "inventory changed after simulate")


@case("E2E-10", "Commit the simulated plan")
def e2e_10(ctx: Ctx):
    plan = ctx.state.get("plan")
    if plan is None:
        plan = expect(ctx.call("NGO", "POST", "/allocations/simulate", body={"solver_mode": "GREEDY"}), 200, "POST /allocations/simulate")
    if not plan["allocations"]:
        raise Skip("the simulation produced no allocation lines to commit (nothing approved and in stock)")
    lines = commit_lines(plan["allocations"])
    before_inv = ctx.inventory()
    before_req = {r["request_id"]: r for r in ctx.get_all_requests()}
    data = expect(commit(ctx, lines), 201, "POST /allocations/commit")
    need(data.get("status") == "COMMITTED" and data.get("allocation_id"), f"commit must return a COMMITTED allocation, got {data}")
    after_inv = ctx.inventory()
    for inv_id, qty in sums_by_inventory(lines).items():
        need(after_inv[inv_id]["quantity_available"] == before_inv[inv_id]["quantity_available"] - qty,
             f"{inv_id}: expected {before_inv[inv_id]['quantity_available'] - qty} left, found {after_inv[inv_id]['quantity_available']}")
    untouched = set(before_inv) - set(sums_by_inventory(lines))
    need(all(after_inv[i]["quantity_available"] == before_inv[i]["quantity_available"] for i in untouched), "an inventory record outside the plan changed")
    after_req = {r["request_id"]: r for r in ctx.get_all_requests()}
    for rid in {l["request_id"] for l in lines}:
        got = {(i["resource_type"]): i["quantity_allocated"] for i in after_req[rid]["items"]}
        added: dict = {}
        for l in lines:
            if l["request_id"] == rid:
                added[l["resource_type"]] = added.get(l["resource_type"], 0) + l["quantity"]
        full = all(got[i["resource_type"]] == i["quantity_requested"] for i in after_req[rid]["items"])
        expected = "ALLOCATED" if full else "PARTIALLY_FULFILLED"
        need(after_req[rid]["status"] == expected, f"{rid}: expected {expected}, got {after_req[rid]['status']}")
        for rt, q in added.items():
            prev = next(i["quantity_allocated"] for i in before_req[rid]["items"] if i["resource_type"] == rt)
            need(got[rt] == prev + q, f"{rid} {rt}: quantity_allocated should be {prev + q}, got {got[rt]}")
    stored = expect(ctx.call("NGO", "GET", f"/allocations/{data['allocation_id']}"), 200, "GET /allocations/{id}")
    need(len(stored["lines"]) == len(lines), f"stored allocation has {len(stored['lines'])} lines, committed {len(lines)}")
    ctx.state.update(allocation_id=data["allocation_id"], committed_lines=lines, inv_after_commit=after_inv)


@case("E2E-11", "Commit the same plan again with a new key is rejected")
def e2e_11(ctx: Ctx):
    lines = ctx.state.get("committed_lines")
    if not lines:
        raise Skip("needs the committed plan from E2E-10")
    before = ctx.inventory()
    resp = commit(ctx, lines)
    need(resp.status == 409 and resp.code in ("INVALID_STATE", "INSUFFICIENT_INVENTORY"),
         f"expected 409 INVALID_STATE or INSUFFICIENT_INVENTORY, got HTTP {resp.status} {resp.code}: {resp.short()}")
    after = ctx.inventory()
    need(all(v["quantity_available"] >= 0 for v in after.values()), "inventory went negative")
    need({k: v["quantity_available"] for k, v in before.items()} == {k: v["quantity_available"] for k, v in after.items()}, "a rejected commit changed inventory")


@case("E2E-12", "Two simultaneous commits competing for the same stock: one wins")
def e2e_12(ctx: Ctx):
    inv = ctx.inventory()
    pick = max(inv.values(), key=lambda i: i["quantity_available"])
    available, resource = pick["quantity_available"], pick["resource_type"]
    qty = min(available, 10000)
    if available < 2 or 2 * qty <= available:
        raise Skip(f"needs one inventory record with 2 to 20000 units left to compete for; largest is {available}")
    rids = []
    for who in ("REQUESTER", "REQUESTER2"):
        rid = ctx.create_request(who=who, resource=resource, quantity=qty)["request_id"]
        expect(ctx.approve(rid), 200, f"approve {rid}")
        rids.append(rid)
    lines = [[{"request_id": r, "resource_type": resource, "inventory_id": pick["inventory_id"], "quantity": qty, "priority_score": 50.0, "explanation": None}] for r in rids]
    barrier, results = threading.Barrier(2), [None, None]

    def worker(i):
        barrier.wait()
        try:
            results[i] = commit(ctx, lines[i])
        except NetworkProblem as err:
            results[i] = err
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    need(all(isinstance(r, Resp) for r in results), f"a commit call failed at network level: {results}")
    statuses = sorted(r.status for r in results)
    need(statuses == [201, 409], f"expected one 201 and one 409, got {statuses}: {[r.short() for r in results]}")
    loser = next(r for r in results if r.status == 409)
    need(loser.code == "INSUFFICIENT_INVENTORY", f"the losing commit must fail with INSUFFICIENT_INVENTORY, got {loser.code}")
    left = ctx.inventory()[pick["inventory_id"]]["quantity_available"]
    need(left == available - qty and left >= 0, f"{pick['inventory_id']}: expected {available - qty} left, found {left}")


def find_deliverable(ctx: Ctx):
    """A fully ALLOCATED request with no deliveries yet, and the (allocation, depot) pairs that supply it."""
    allocations = expect(ctx.call("NGO", "GET", "/allocations"), 200, "GET /allocations")["items"]
    requests = ctx.get_all_requests()
    existing = expect(ctx.call("NGO", "GET", "/deliveries", query={"limit": 100}), 200, "GET /deliveries")["items"]
    taken = {d["request_id"] for d in existing}
    options = []
    for r in requests:
        if r["status"] != "ALLOCATED" or r["request_id"] in taken:
            continue
        pairs = sorted({(a["allocation_id"], l["depot_id"]) for a in allocations for l in a["lines"] if l["request_id"] == r["request_id"]})
        if pairs:
            options.append((len(pairs), r["request_id"], pairs))
    return min(options) if options else None


def assign(ctx: Ctx, allocation_id: str, request_id: str, depot_id: str, volunteer: str = "USR-4001") -> Resp:
    return ctx.call("NGO", "POST", "/deliveries", key=str(uuid.uuid4()), body={
        "allocation_id": allocation_id, "request_id": request_id, "depot_id": depot_id, "volunteer_id": volunteer, "notes": "E2E"})


def set_status(ctx: Ctx, who: str, delivery_id: str, status: str, **extra) -> Resp:
    return ctx.call(who, "PATCH", f"/deliveries/{delivery_id}/status", body={"status": status, **extra})


@case("E2E-13", "Assign a delivery, walk statuses in order, try to skip one")
def e2e_13(ctx: Ctx):
    found = find_deliverable(ctx)
    if not found:
        raise Skip("needs a fully ALLOCATED request without deliveries (run E2E-10 on a fresh seed first)")
    _, request_id, pairs = found
    allocation_id, depot_id = pairs[0]
    d = expect(assign(ctx, allocation_id, request_id, depot_id), 201, "POST /deliveries")
    need(d["status"] == "ASSIGNED" and d["volunteer_id"] == "USR-4001", f"new delivery must be ASSIGNED to USR-4001, got {d['status']} / {d['volunteer_id']}")
    need(d["items"], "delivery items must be built from the allocation lines")
    did = d["delivery_id"]
    expect(set_status(ctx, "VOL1", did, "ACCEPTED"), 200, "ASSIGNED -> ACCEPTED")
    expect(set_status(ctx, "VOL1", did, "IN_TRANSIT"), 409, "ACCEPTED -> IN_TRANSIT (skips PICKED_UP)", "INVALID_TRANSITION")
    expect(set_status(ctx, "VOL1", did, "PICKED_UP"), 200, "ACCEPTED -> PICKED_UP")
    expect(set_status(ctx, "VOL1", did, "IN_TRANSIT"), 200, "PICKED_UP -> IN_TRANSIT")
    expect(set_status(ctx, "VOL1", did, "DELIVERED"), 400, "DELIVERED without proof", "VALIDATION_ERROR")
    now = expect(ctx.call("VOL1", "GET", f"/deliveries/{did}"), 200, "GET /deliveries/{id}")
    need(now["status"] == "IN_TRANSIT", f"failed updates must not change the status; it is {now['status']}")
    ctx.state["delivery"] = {"request_id": request_id, "delivery_id": did, "pairs": pairs}


@case("E2E-14", "Complete all deliveries for a fully allocated request")
def e2e_14(ctx: Ctx):
    info = ctx.state.get("delivery")
    if not info:
        raise Skip("needs the delivery created in E2E-13")
    rid = info["request_id"]
    rate_before = ctx.summary()["fulfillment_rate"]
    delivered = []

    def finish(did):
        proof = ctx.upload_png("VOL1", "DELIVERY_PROOF")
        need(proof.startswith("proof/USR-4001/"), f"proof key should sit under proof/USR-4001/, got {proof}")
        data = expect(set_status(ctx, "VOL1", did, "DELIVERED", proof_key=proof, notes="E2E handover"), 200, "-> DELIVERED with proof")
        need(data["status"] == "DELIVERED" and data["proof"], "delivered delivery must carry its proof")
        delivered.append(did)

    finish(info["delivery_id"])
    for allocation_id, depot_id in info["pairs"][1:]:
        did = expect(assign(ctx, allocation_id, rid, depot_id), 201, "POST /deliveries")["delivery_id"]
        for status in ("ACCEPTED", "PICKED_UP", "IN_TRANSIT"):
            expect(set_status(ctx, "VOL1", did, status), 200, f"-> {status}")
        finish(did)
    req = expect(ctx.call("NGO", "GET", f"/requests/{rid}"), 200, "GET /requests/{id}")
    need(req["status"] == "FULFILLED", f"{rid} should be FULFILLED after all deliveries, got {req['status']}")
    need(all(i["quantity_delivered"] == i["quantity_requested"] for i in req["items"]), f"{rid}: quantity_delivered must equal quantity_requested")
    rate_after = ctx.summary()["fulfillment_rate"]
    need(rate_after > rate_before, f"fulfillment_rate should increase ({rate_before} -> {rate_after})")
    markers = expect(ctx.call("NGO", "GET", "/map/markers"), 200, "GET /map/markers")["markers"]
    by_ref = {m["ref_id"]: m for m in markers}
    need(by_ref.get(rid, {}).get("status") == "FULFILLED", f"map marker for {rid} should show FULFILLED, shows {by_ref.get(rid, {}).get('status')}")
    for did in delivered:
        need(by_ref.get(did, {}).get("status") == "DELIVERED", f"map marker for {did} should show DELIVERED, shows {by_ref.get(did, {}).get('status')}")
    one = expect(ctx.call("NGO", "GET", f"/deliveries/{delivered[0]}"), 200, "GET /deliveries/{id}")
    need(one.get("proof_url"), "GET /deliveries/{id} should return a proof_url once delivered")


@case("E2E-15", "Donor submits a donation; inventory rises by exactly that amount")
def e2e_15(ctx: Ctx):
    before = ctx.inventory()
    target = next((i for i in before.values() if i["resource_type"] == "BLANKETS" and i["depot_id"] == "DEP-0001"), None)
    need(target is not None, "no BLANKETS inventory record found for DEP-0001")
    data = expect(ctx.call("DONOR", "POST", "/donations", key=str(uuid.uuid4()),
                           body={"depot_id": "DEP-0001", "items": [{"resource_type": "BLANKETS", "quantity": 7}], "note": "E2E donation"}),
                  201, "POST /donations")
    need(data["status"] == "RECEIVED", f"donation status should be RECEIVED, got {data['status']}")
    after = ctx.inventory()
    need(after[target["inventory_id"]]["quantity_available"] == target["quantity_available"] + 7,
         f"{target['inventory_id']}: expected {target['quantity_available'] + 7}, found {after[target['inventory_id']]['quantity_available']}")
    others = [i for i in before if i != target["inventory_id"]]
    need(all(after[i]["quantity_available"] == before[i]["quantity_available"] for i in others), "a donation changed an unrelated inventory record")
    mine = expect(ctx.call("DONOR", "GET", "/donations"), 200, "GET /donations")["items"]
    need(any(d["donation_id"] == data["donation_id"] for d in mine), "the donor cannot see their own donation")


@case("E2E-16", "A volunteer opening another volunteer's delivery gets 403")
def e2e_16(ctx: Ctx):
    info = ctx.state.get("delivery")
    delivery_id = info["delivery_id"] if info else None
    if not delivery_id:
        mine = expect(ctx.call("NGO", "GET", "/deliveries", query={"volunteer_id": "USR-4001", "limit": 1}), 200, "GET /deliveries")["items"]
        delivery_id = mine[0]["delivery_id"] if mine else None
    if not delivery_id:
        raise Skip("needs a delivery assigned to USR-4001 (run E2E-13 first)")
    expect(ctx.call("VOL2", "GET", f"/deliveries/{delivery_id}"), 403, "VOL2 reads VOL1's delivery", "FORBIDDEN")
    expect(set_status(ctx, "VOL2", delivery_id, "ACCEPTED"), 403, "VOL2 updates VOL1's delivery", "FORBIDDEN")
    listed = expect(ctx.call("VOL2", "GET", "/deliveries"), 200, "VOL2 lists deliveries")["items"]
    need(all(d["volunteer_id"] == "USR-4002" for d in listed), "a volunteer's list must contain only their own deliveries")


@case("E2E-17", "Open the app on a phone-width window")
def e2e_17(ctx: Ctx):
    raise Manual("UI check: open the app at about 390 px wide as each role; every dashboard is usable and the map is visible")


# ============================================================================ preflight and runner

def preflight(ctx: Ctx) -> list[str]:
    """Logs in as every account and decides whether the stack is in the fresh seed state. Returns notes to print."""
    for who in ACCOUNTS:
        ctx.token(who)
    notes = []
    requests = {r["request_id"]: r["status"] for r in ctx.get_all_requests()}
    allocations = expect(ctx.call("NGO", "GET", "/allocations"), 200, "GET /allocations")["items"]
    totals = expect(ctx.call("NGO", "GET", "/inventory"), 200, "GET /inventory").get("totals")
    reasons = []
    if requests != SEED_REQUEST_STATUS:
        reasons.append(f"requests differ from the seed ({len(requests)} found, expected the 8 seeded ones in their seeded statuses)")
    if allocations:
        reasons.append(f"{len(allocations)} allocation(s) already exist")
    if totals != SEED_TOTALS:
        reasons.append(f"inventory totals are {totals}, seed has {SEED_TOTALS}")
    ctx.fresh = not reasons
    if reasons:
        notes.append("Stack is not in the fresh seed state: " + "; ".join(reasons))
        notes.append("E2E-08 and E2E-09 will be skipped. Reseed with: python scripts/seed_demo_data.py --reset --yes")
    return notes


@dataclass
class Result:
    case_id: str
    title: str
    status: str
    detail: str = ""
    seconds: float = 0.0


def run_case(ctx: Ctx, case_id: str, title: str, fn) -> Result:
    started = time.time()
    status, detail = "PASS", ""
    try:
        fn(ctx)
    except Fail as err:
        status, detail = "FAIL", str(err)
    except Skip as err:
        status, detail = "SKIP", str(err)
    except Partial as err:
        status, detail = "PARTIAL", str(err)
    except Manual as err:
        status, detail = "MANUAL", str(err)
    except NetworkProblem as err:
        status, detail = "FAIL", f"network error: {err}"
    except (KeyError, TypeError, IndexError, AttributeError, ValueError, StopIteration) as err:
        status, detail = "FAIL", f"response did not have the expected shape ({type(err).__name__}: {err})"
    return Result(case_id, title, status, detail, round(time.time() - started, 2))


def main(argv=None, out=print) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", help="API root, e.g. https://abc.execute-api.ap-south-1.amazonaws.com/dev (paths under /api/v1 are added)")
    p.add_argument("--access-code", help="demo access code (or env WARMLINK_ACCESS_CODE)")
    p.add_argument("--only", help="comma-separated case ids, e.g. E2E-13,E2E-14")
    p.add_argument("--list", action="store_true", help="list the cases and exit")
    p.add_argument("--milp-off", action="store_true", help="MILP has been disabled on the stack, so E2E-09 can run")
    p.add_argument("--bedrock-broken", action="store_true", help="Bedrock has been broken on purpose, so E2E-04 can run")
    p.add_argument("--json", metavar="FILE", help="also write the results as JSON")
    p.add_argument("--verbose", action="store_true", help="print details for every case")
    p.add_argument("--timeout", type=float, default=60.0)
    args = p.parse_args(argv)

    if args.list:
        for cid, title, _ in CASES:
            out(f"{cid}  {title}")
        return 0
    import os
    code = args.access_code or os.environ.get("WARMLINK_ACCESS_CODE")
    if not args.base_url or not code:
        out("error: --base-url and --access-code (or WARMLINK_ACCESS_CODE) are required")
        return 2
    wanted = {c.strip().upper() for c in args.only.split(",")} if args.only else None
    known = {c[0] for c in CASES}
    if wanted and wanted - known:
        out(f"error: unknown case id(s): {', '.join(sorted(wanted - known))}")
        return 2

    ctx = Ctx(Client(args.base_url, args.timeout), code, milp_off=args.milp_off, bedrock_broken=args.bedrock_broken)
    try:
        notes = preflight(ctx)
    except NetworkProblem as err:
        out(f"error: cannot reach the stack: {err}")
        return 2
    except Fail as err:
        out(f"error: preflight failed (is the access code right and the seed loaded?): {err}")
        return 2

    out(f"WarmLink E2E against {args.base_url}")
    for note in notes:
        out(f"NOTE: {note}")
    results = []
    for cid, title, fn in CASES:
        if wanted and cid not in wanted:
            continue
        r = run_case(ctx, cid, title, fn)
        results.append(r)
        out(f"{r.status:<8} {r.case_id}  {title}")
        if r.detail and (r.status != "PASS" or args.verbose):
            out(f"           {r.detail}")
    counts = {s: sum(1 for r in results if r.status == s) for s in ("PASS", "PARTIAL", "FAIL", "SKIP", "MANUAL")}
    out("Summary: " + ", ".join(f"{n} {s.lower()}" for s, n in counts.items()))
    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"base_url": args.base_url, "fresh_seed": ctx.fresh, "counts": counts, "results": [r.__dict__ for r in results]}, fh, indent=2)
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
