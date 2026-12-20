"""A whole fake WarmLink API on localhost, for testing scripts/e2e.py. Test helper only, not part of the product.

Delivery, analytics and map routes run Maps-Ops' REAL handlers (operations/*) over an in-memory store.
Everything owned by Backend and AI-Allocation (auth, requests, donations, inventory, allocation, uploads, AI, audit) is a small stand-in
that follows architecture section 7 closely enough for the E2E cases. Flags let a test break behaviour on purpose.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

from operations import analytics_handler, deliveries_handler, delivery_rules as rules, map_handler
from operations.delivery_rules import RuleError
from operations.demo_data import DEPOTS, build_dataset, depot_records
from operations.tests.fakes import Backend, make_deps

ACCESS_CODE = "demo-code"
NOW = datetime(2026, 12, 18, 12, 0, 0)
DEMO_USERS = {"USR-1001": "REQUESTER", "USR-1002": "REQUESTER", "USR-2001": "DONOR", "USR-3001": "NGO", "USR-4001": "VOLUNTEER", "USR-4002": "VOLUNTEER"}
SEVERITY_SCORE = {"LOW": 25, "MEDIUM": 50, "HIGH": 75, "CRITICAL": 100}
GROUP_WEIGHT = {"CHILDREN": 30, "PREGNANT": 30, "ELDERLY": 25, "DISABLED": 25, "HOMELESS": 25}
RESOURCES = ("BLANKETS", "WINTER_CLOTHES", "FOOD")
ELIGIBLE = ("APPROVED", "PARTIALLY_FULFILLED")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class FakeStack:
    def __init__(self, milp_available=True, bedrock_broken=False, with_deliveries=False, broken_commit_checks=False):
        self.milp_available, self.bedrock_broken, self.broken_commit_checks = milp_available, bedrock_broken, broken_commit_checks
        self.lock = threading.Lock()
        self.tokens: dict[str, dict] = {}
        self.idem: dict[tuple, dict] = {}
        self.s3_keys: set[str] = set()
        b = self.b = Backend()
        ds = build_dataset(NOW, with_deliveries)
        b.users = {uid: {"user_id": uid, "name": uid, "role": role} for uid, role in DEMO_USERS.items()}
        b.requests = {r["request_id"]: r for r in ds.tables["requests"]}
        b.inventory = ds.tables["inventory"]
        b.depots = {d["depot_id"]: d for d in depot_records()}
        b.allocations = {a["allocation_id"]: a for a in ds.tables["allocations"]}
        b.deliveries = {d["delivery_id"]: d for d in ds.tables["deliveries"]}
        b.donations = list(ds.tables["donations"])
        b.audit = list(ds.tables["audit"])
        self.counters = dict(ds.counters)
        b.next_id = self.next_id
        self.deps = make_deps(b)
        self.port = 0
        self._server = None
        self.routes = [
            ("POST", r"/auth/demo-login", self.login, False),
            ("GET", r"/auth/me", self.me, True),
            ("POST", r"/uploads/presign", self.presign, True),
            ("POST", r"/ai/extract", self.ai_extract, True),
            ("POST", r"/requests", self.create_request, True),
            ("GET", r"/requests", self.list_requests, True),
            ("GET", r"/requests/(?P<id>[^/]+)", self.get_request, True),
            ("PATCH", r"/requests/(?P<id>[^/]+)/verification", self.verify, True),
            ("POST", r"/donations", self.create_donation, True),
            ("GET", r"/donations", self.list_donations, True),
            ("GET", r"/inventory", self.get_inventory, True),
            ("POST", r"/allocations/simulate", self.simulate, True),
            ("POST", r"/allocations/commit", self.commit, True),
            ("GET", r"/allocations", self.list_allocations, True),
            ("GET", r"/allocations/(?P<id>[^/]+)", self.get_allocation, True),
            ("GET", r"/audit", self.get_audit, True),
            ("POST", r"/deliveries", lambda e, c: deliveries_handler.create_delivery(e, deps=self.deps), True),
            ("GET", r"/deliveries", lambda e, c: deliveries_handler.list_deliveries(e, deps=self.deps), True),
            ("GET", r"/deliveries/(?P<id>[^/]+)", lambda e, c: deliveries_handler.get_delivery(e, deps=self.deps), True),
            ("PATCH", r"/deliveries/(?P<id>[^/]+)/status", lambda e, c: deliveries_handler.update_delivery_status(e, deps=self.deps), True),
            ("GET", r"/analytics/summary", lambda e, c: analytics_handler.get_summary(e, deps=self.deps), True),
            ("GET", r"/analytics/resources", lambda e, c: analytics_handler.get_resources(e, deps=self.deps), True),
            ("GET", r"/map/markers", lambda e, c: map_handler.get_markers(e, deps=self.deps), True),
        ]

    # ---------------------------------------------------------------- server plumbing
    def start(self):
        stack = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                status, payload = stack.dispatch(self.command, self.path, dict(self.headers), raw)
                body = b"" if payload is None else payload.encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PATCH = _serve

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def dispatch(self, method, raw_path, headers, raw):
        parsed = urlparse(raw_path)
        path = parsed.path
        if method == "POST" and path == "/_s3":                     # the fake S3 upload target
            self.s3_keys.add(self._multipart_key(raw))
            return 204, None
        if not path.startswith("/api/v1"):
            return self._wrap(self.deps.error("NOT_FOUND", "Unknown path"))
        path = path[len("/api/v1"):]
        header = {k.lower(): v for k, v in headers.items()}
        event = {"headers": headers, "queryStringParameters": dict(parse_qsl(parsed.query)) or None,
                 "pathParameters": None, "body": raw.decode() if raw else None}
        with self.lock:                                              # one request at a time: simple and deterministic
            for m, pattern, fn, needs_auth in self.routes:
                match = re.fullmatch(pattern, path)
                if m != method or not match:
                    continue
                event["pathParameters"] = match.groupdict() or None
                if needs_auth:
                    token = header.get("authorization", "").removeprefix("Bearer ").strip()
                    caller = self.tokens.get(token)
                    if not caller:
                        return self._wrap(self.deps.error("UNAUTHENTICATED", "Missing or invalid token."))
                    event["test_caller"] = caller
                else:
                    caller = None
                try:
                    return self._wrap(fn(event, caller))
                except RuleError as err:
                    return self._wrap(self.deps.error(err.code, err.message, err.details))
            return self._wrap(self.deps.error("NOT_FOUND", f"No route for {method} {path}"))

    @staticmethod
    def _wrap(resp):
        return resp["statusCode"], resp["body"]

    @staticmethod
    def _multipart_key(raw: bytes) -> str:
        m = re.search(rb'name="key"\r\n\r\n([^\r]+)', raw)
        return m.group(1).decode() if m else ""

    # ---------------------------------------------------------------- helpers
    def next_id(self, prefix):
        self.counters[prefix] = self.counters.get(prefix, 0) + 1
        return f"{prefix}-{self.counters[prefix]:04d}"

    def ok(self, data, status=200):
        return self.deps.ok(data, status)

    @staticmethod
    def need_role(caller, *roles):
        if caller["role"] not in roles:
            raise RuleError("FORBIDDEN", "Your role is not allowed to do this.")

    @staticmethod
    def body(event, allowed=None):
        raw = event.get("body")
        try:
            data = json.loads(raw) if raw else None
        except ValueError:
            raise RuleError("VALIDATION_ERROR", "Body is not valid JSON.") from None
        if not isinstance(data, dict):
            raise RuleError("VALIDATION_ERROR", "Body must be a JSON object.")
        return data

    def log(self, caller, action, entity_type, entity_id, details=None):
        self.b.audit.append(self.deps.make_audit(caller, action, entity_type, entity_id, details or {}))

    def idempotent(self, event, caller, payload, create):
        key = rules.validate_idempotency_key(event["headers"])
        digest = rules.payload_hash(payload)
        stored = self.idem.get((caller["user_id"], key))
        if stored:
            if stored["hash"] != digest:
                raise RuleError("VALIDATION_ERROR", "Idempotency-Key reused with a different payload.")
            return self.ok(stored["data"], stored["status"])
        data = create()
        self.idem[(caller["user_id"], key)] = {"hash": digest, "data": data, "status": 201}
        return self.ok(data, 201)

    # ---------------------------------------------------------------- auth, uploads, AI
    def login(self, event, _caller):
        body = self.body(event)
        account = body.get("account_id")
        if account not in DEMO_USERS:
            raise RuleError("VALIDATION_ERROR", "Unknown account_id.")
        if body.get("access_code") != ACCESS_CODE:
            raise RuleError("UNAUTHENTICATED", "Wrong access code.")
        token = uuid.uuid4().hex
        self.tokens[token] = {"user_id": account, "role": DEMO_USERS[account]}
        return self.ok({"token": token, "expires_in": 7200, "user": self.b.users[account]})

    def me(self, event, caller):
        return self.ok({"user": self.b.users[caller["user_id"]]})

    def presign(self, event, caller):
        self.need_role(caller, "REQUESTER", "VOLUNTEER")
        body = self.body(event)
        purpose = body.get("purpose")
        if (caller["role"], purpose) not in (("REQUESTER", "REQUEST_EVIDENCE"), ("VOLUNTEER", "DELIVERY_PROOF")):
            raise RuleError("FORBIDDEN", "That purpose is not allowed for your role.")
        if body.get("content_type") not in ("image/jpeg", "image/png", "image/webp"):
            raise RuleError("VALIDATION_ERROR", "Unsupported content_type.")
        folder = "evidence" if purpose == "REQUEST_EVIDENCE" else "proof"
        key = f"{folder}/{caller['user_id']}/{uuid.uuid4()}.png"
        return self.ok({"upload_url": f"{self.url}/_s3", "fields": {"key": key}, "s3_key": key, "expires_in": 300})

    def ai_extract(self, event, caller):
        self.need_role(caller, "REQUESTER", "NGO")
        body = self.body(event)
        desc = body.get("description")
        if not isinstance(desc, str) or not 10 <= len(desc) <= 2000:
            raise RuleError("VALIDATION_ERROR", "description must be 10 to 2000 characters.")
        for key in body.get("image_keys", []):
            if not key.startswith(f"evidence/{caller['user_id']}/"):
                raise RuleError("FORBIDDEN", "image_keys must be your own uploads.")
        if self.bedrock_broken:
            ex = {"beneficiaries": None, "items": [], "vulnerable_groups": [], "severity": "MEDIUM", "confidence": 0,
                  "requires_human_verification": True, "summary": "Automatic extraction unavailable."}
            return self.ok({"extraction": ex, "source": "FALLBACK"})
        ex = {"beneficiaries": 5, "items": [{"resource_type": "BLANKETS", "quantity": 6}], "vulnerable_groups": ["CHILDREN"],
              "severity": "HIGH", "confidence": 0.82, "requires_human_verification": False, "summary": "Family needs blankets."}
        return self.ok({"extraction": ex, "source": "BEDROCK"})

    # ---------------------------------------------------------------- requests
    def create_request(self, event, caller):
        self.need_role(caller, "REQUESTER")
        body = self.body(event)
        problems = []
        loc = body.get("location") or {}
        if not isinstance(body.get("description"), str) or not body["description"].strip():
            problems.append("description")
        if body.get("severity") not in SEVERITY_SCORE:
            problems.append("severity")
        if not isinstance(body.get("beneficiaries"), int) or body["beneficiaries"] < 1:
            problems.append("beneficiaries")
        if not all(isinstance(loc.get(k), (int, float)) for k in ("lat", "lng")):
            problems.append("location")
        items = body.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 3 or any(
                i.get("resource_type") not in RESOURCES or not isinstance(i.get("quantity_requested"), int) or i["quantity_requested"] < 1 for i in items):
            problems.append("items")
        if problems:
            raise RuleError("VALIDATION_ERROR", "Invalid request.", [{"field": p, "issue": "invalid"} for p in problems])

        def create():
            now = self.b.now()
            rid = self.next_id("REQ")
            req = {
                "request_id": rid, "requester_id": caller["user_id"], "description": body["description"], "language": body.get("language", "en"),
                "location": loc, "beneficiaries": body["beneficiaries"], "vulnerable_groups": body.get("vulnerable_groups", []),
                "severity": body["severity"],
                "items": [{"resource_type": i["resource_type"], "quantity_requested": i["quantity_requested"], "quantity_allocated": 0, "quantity_delivered": 0} for i in items],
                "image_keys": body.get("image_keys", []), "ai_extraction": body.get("ai_extraction"),
                "status": "PENDING_VERIFICATION", "verification": None, "approved_at": None, "version": 1, "created_at": now, "updated_at": now,
            }
            self.b.requests[rid] = req
            self.log(caller, "REQUEST_CREATED", "REQUEST", rid, {"severity": req["severity"]})
            return req
        return self.idempotent(event, caller, body, create)

    def list_requests(self, event, caller):
        self.need_role(caller, "REQUESTER", "NGO")
        items = list(self.b.requests.values())
        if caller["role"] == "REQUESTER":
            items = [r for r in items if r["requester_id"] == caller["user_id"]]
        limit = int((event.get("queryStringParameters") or {}).get("limit", 50))
        return self.ok({"items": items[:limit], "count": len(items[:limit])})

    def get_request(self, event, caller):
        self.need_role(caller, "REQUESTER", "NGO")
        req = self.b.requests.get(event["pathParameters"]["id"])
        if not req:
            raise RuleError("NOT_FOUND", "Request not found.")
        if caller["role"] == "REQUESTER" and req["requester_id"] != caller["user_id"]:
            raise RuleError("FORBIDDEN", "Not your request.")
        return self.ok({**req, "image_urls": []})

    def verify(self, event, caller):
        self.need_role(caller, "NGO")
        body = self.body(event)
        req = self.b.requests.get(event["pathParameters"]["id"])
        if body.get("decision") not in ("APPROVE", "REJECT"):
            raise RuleError("VALIDATION_ERROR", "decision must be APPROVE or REJECT.")
        reason = body.get("reason")
        if body["decision"] == "REJECT" and not (isinstance(reason, str) and 3 <= len(reason) <= 500):
            raise RuleError("VALIDATION_ERROR", "A reason of 3 to 500 characters is required to reject.", [{"field": "reason", "issue": "required for REJECT"}])
        if not req:
            raise RuleError("NOT_FOUND", "Request not found.")
        if req["status"] != "PENDING_VERIFICATION":
            raise RuleError("INVALID_STATE", "Request is not pending verification.")
        if body.get("version") != req["version"]:
            raise RuleError("STALE_VERSION", "The request changed since you loaded it.")
        now = self.b.now()
        approve = body["decision"] == "APPROVE"
        req.update(status="APPROVED" if approve else "REJECTED", version=req["version"] + 1, updated_at=now,
                   approved_at=now if approve else None,
                   verification={"decision": body["decision"], "verified_by": caller["user_id"], "reason": reason, "decided_at": now})
        self.log(caller, "REQUEST_APPROVED" if approve else "REQUEST_REJECTED", "REQUEST", req["request_id"], {})
        return self.ok(req)

    # ---------------------------------------------------------------- donations and inventory
    def create_donation(self, event, caller):
        self.need_role(caller, "DONOR")
        body = self.body(event)
        if body.get("depot_id") not in self.b.depots:
            raise RuleError("NOT_FOUND", "Depot not found.")
        items = body.get("items")
        if not isinstance(items, list) or not items or any(i.get("resource_type") not in RESOURCES or not isinstance(i.get("quantity"), int) or i["quantity"] < 1 for i in items):
            raise RuleError("VALIDATION_ERROR", "Invalid items.")

        def create():
            now = self.b.now()
            don = {"donation_id": self.next_id("DON"), "donor_id": caller["user_id"], "depot_id": body["depot_id"], "items": items,
                   "note": body.get("note", ""), "status": "RECEIVED", "created_at": now}
            for item in items:
                for inv in self.b.inventory:
                    if inv["depot_id"] == body["depot_id"] and inv["resource_type"] == item["resource_type"]:
                        inv["quantity_available"] += item["quantity"]
                        inv["version"] += 1
            self.b.donations.append(don)
            self.log(caller, "DONATION_CREATED", "DONATION", don["donation_id"], {})
            return don
        return self.idempotent(event, caller, body, create)

    def list_donations(self, event, caller):
        self.need_role(caller, "DONOR", "NGO")
        items = [d for d in self.b.donations if caller["role"] == "NGO" or d["donor_id"] == caller["user_id"]]
        return self.ok({"items": items, "count": len(items)})

    def get_inventory(self, event, caller):
        self.need_role(caller, "NGO", "DONOR")
        totals: dict = {}
        for inv in self.b.inventory:
            totals[inv["resource_type"]] = totals.get(inv["resource_type"], 0) + inv["quantity_available"]
        return self.ok({"items": self.b.inventory, "totals": totals, "count": len(self.b.inventory)})

    # ---------------------------------------------------------------- allocation (a simplified stand-in for AI-Allocation's engine and Backend's commit)
    def score(self, req):
        s = SEVERITY_SCORE[req["severity"]]
        v = min(100, sum(GROUP_WEIGHT.get(g, 0) for g in req["vulnerable_groups"]))
        n = min(100, 100 * req["beneficiaries"] / 50)
        return s, v, n, round(0.30 * s + 0.25 * v + 0.20 * n, 2)

    def simulate(self, event, caller):
        self.need_role(caller, "NGO")
        mode = self.body(event).get("solver_mode")
        if mode not in ("GREEDY", "MILP", "HYBRID"):
            raise RuleError("VALIDATION_ERROR", "Invalid solver_mode.")
        stock = {i["inventory_id"]: i["quantity_available"] for i in self.b.inventory}
        eligible = [r for r in self.b.requests.values() if r["status"] in ELIGIBLE]
        ranked = sorted(eligible, key=lambda r: (-self.score(r)[3], r["approved_at"] or "", r["request_id"]))
        allocations, unmet, scores = [], [], []
        for rank, req in enumerate(ranked, start=1):
            s, v, n, p = self.score(req)
            scores.append({"request_id": req["request_id"], "priority_score": p, "rank": rank, "components": {"S": s, "V": v, "N": n, "W": 0, "L": 0}})
            for item in req["items"]:
                need_qty = item["quantity_requested"] - item["quantity_allocated"]
                for inv in self.b.inventory:
                    if need_qty <= 0:
                        break
                    if inv["resource_type"] != item["resource_type"] or stock[inv["inventory_id"]] <= 0:
                        continue
                    take = min(need_qty, stock[inv["inventory_id"]])
                    stock[inv["inventory_id"]] -= take
                    need_qty -= take
                    allocations.append({"request_id": req["request_id"], "resource_type": item["resource_type"], "inventory_id": inv["inventory_id"],
                                        "depot_id": inv["depot_id"], "quantity": take, "priority_score": p, "rank": rank})
                if need_qty > 0:
                    unmet.append({"request_id": req["request_id"], "resource_type": item["resource_type"], "quantity": need_qty})
        fallback = mode in ("MILP", "HYBRID") and not self.milp_available
        return self.ok({
            "solver_used": "GREEDY" if (mode == "GREEDY" or fallback) else "MILP", "fallback_used": fallback,
            "fallback_reason": "MILP_IMPORT_ERROR" if fallback else None, "objective_value": float(sum(a["quantity"] * a["priority_score"] for a in allocations)),
            "allocations": allocations, "request_scores": scores, "unmet": unmet,
            "remaining_inventory": [{"inventory_id": k, "quantity_available": v} for k, v in stock.items()],
            "generated_at": self.b.now()})

    def commit(self, event, caller):
        self.need_role(caller, "NGO")
        body = self.body(event)
        lines = body.get("lines")
        if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
            raise RuleError("VALIDATION_ERROR", "1 to 40 lines are required.")
        inv_by_id = {i["inventory_id"]: i for i in self.b.inventory}

        def create():
            for l in lines:
                req = self.b.requests.get(l.get("request_id"))
                if req is None or l.get("inventory_id") not in inv_by_id:
                    raise RuleError("NOT_FOUND", "Unknown request or inventory record.")
                if req["status"] not in ELIGIBLE:
                    raise RuleError("INVALID_STATE", f"{req['request_id']} is {req['status']} and cannot receive an allocation.")
            used: dict = {}
            for l in lines:
                req, inv = self.b.requests[l["request_id"]], inv_by_id[l["inventory_id"]]
                item = next((i for i in req["items"] if i["resource_type"] == l["resource_type"]), None)
                if item is None or inv["resource_type"] != l["resource_type"] or not isinstance(l.get("quantity"), int) or l["quantity"] < 1:
                    raise RuleError("VALIDATION_ERROR", "Invalid line.")
                if l["quantity"] > item["quantity_requested"] - item["quantity_allocated"]:
                    raise RuleError("VALIDATION_ERROR", "quantity exceeds what is still requested.")
                used[l["inventory_id"]] = used.get(l["inventory_id"], 0) + l["quantity"]
            if not self.broken_commit_checks:
                for inv_id, qty in used.items():
                    if qty > inv_by_id[inv_id]["quantity_available"]:
                        raise RuleError("INSUFFICIENT_INVENTORY", f"{inv_id} has only {inv_by_id[inv_id]['quantity_available']} left.")
            now = self.b.now()
            for inv_id, qty in used.items():
                inv_by_id[inv_id]["quantity_available"] -= qty
                inv_by_id[inv_id]["version"] += 1
            for l in lines:
                req = self.b.requests[l["request_id"]]
                next(i for i in req["items"] if i["resource_type"] == l["resource_type"])["quantity_allocated"] += l["quantity"]
                req["version"] += 1
                req["updated_at"] = now
                req["status"] = "ALLOCATED" if all(i["quantity_allocated"] == i["quantity_requested"] for i in req["items"]) else "PARTIALLY_FULFILLED"
            alloc = {"allocation_id": self.next_id("ALC"), "created_by": caller["user_id"], "solver_used": body.get("solver_used", "GREEDY"),
                     "fallback_used": bool(body.get("fallback_used")), "status": "COMMITTED", "created_at": now,
                     "lines": [{**l, "depot_id": inv_by_id[l["inventory_id"]]["depot_id"]} for l in lines]}
            self.b.allocations[alloc["allocation_id"]] = alloc
            self.log(caller, "ALLOCATION_COMMITTED", "ALLOCATION", alloc["allocation_id"], {"lines": len(lines)})
            return alloc
        return self.idempotent(event, caller, body, create)

    def list_allocations(self, event, caller):
        self.need_role(caller, "NGO")
        items = list(self.b.allocations.values())
        return self.ok({"items": items, "count": len(items)})

    def get_allocation(self, event, caller):
        self.need_role(caller, "NGO")
        alloc = self.b.allocations.get(event["pathParameters"]["id"])
        if not alloc:
            raise RuleError("NOT_FOUND", "Allocation not found.")
        return self.ok(alloc)

    def get_audit(self, event, caller):
        self.need_role(caller, "NGO")
        q = event.get("queryStringParameters") or {}
        items = [a for a in reversed(self.b.audit) if q.get("entity_id") in (None, a["entity_id"]) and q.get("action") in (None, a["action"])]
        return self.ok({"items": items, "count": len(items)})
