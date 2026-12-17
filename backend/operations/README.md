# operations (Person 4)

Deliveries, analytics and map handlers, seed data and the E2E script. Status: **steps 2 to 6 of 7 done**. The demo comes next.

## delivery_rules.py
Pure functions (no AWS, no clock) for the delivery lifecycle in architecture sections 6.2, 6.3 and 7.9.
Failures raise `RuleError(code, message, details)`; handlers map `code` to P2's error responses.

| Function | Purpose |
|---|---|
| `next_status(current)` | Only allowed next status, `None` after `DELIVERED` |
| `validate_transition(current, new)` | `INVALID_TRANSITION` unless `new` is exactly the next step; `VALIDATION_ERROR` for an unknown status |
| `validate_status_update(delivery, new, caller_id, proof_key, notes)` | Ownership (`FORBIDDEN`), transition, then `proof_key` rules for `DELIVERED` |
| `validate_proof_key(key, user_id)` | Must start with `proof/{user_id}/`, non-empty name, no `..` |
| `apply_status_update(delivery, update, by, now)` | Returns a new delivery with status, history, proof, notes and `updated_at` set |
| `validate_create_payload(body)` | Checks the `POST /deliveries` body and ID formats |
| `build_items_from_allocation(allocation, request_id, depot_id)` | Delivery `items` from matching allocation lines |

Behaviour worth knowing: a `proof_key` sent with a status other than `DELIVERED` is ignored, not stored.
Omitted `notes` keep the existing notes.

Sample (from the E2E-13 walk):
```json
{"status": "DELIVERED", "proof_key": "proof/USR-4001/abc.jpg", "notes": "Handed to family"}
```

## deliveries_handler.py
Lambda proxy handlers, exactly section 7.9. Each is `fn(event, context=None, deps=None)`.

| Function | Endpoint | Roles | Errors |
|---|---|---|---|
| `create_delivery` | `POST /deliveries` (201) | NGO, `Idempotency-Key` | `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`, `NOT_FOUND`, `ALREADY_EXISTS`, `FORBIDDEN` |
| `list_deliveries` | `GET /deliveries` | NGO all, VOLUNTEER own | `VALIDATION_ERROR`, `FORBIDDEN` |
| `get_delivery` | `GET /deliveries/{id}` (adds `proof_url`) | NGO, VOLUNTEER own | `NOT_FOUND`, `FORBIDDEN` |
| `update_delivery_status` | `PATCH /deliveries/{id}/status` | VOLUNTEER own | `VALIDATION_ERROR`, `NOT_FOUND`, `FORBIDDEN`, `INVALID_TRANSITION`, `STALE_VERSION` |

Idempotency: same key and same payload replays the stored response and writes nothing; same key with a different payload is `VALIDATION_ERROR`.
`DELIVERED` goes through P2's `record_delivery_tx`; every other step uses a conditional update on the current status.

`deps.py` is the single seam to Person 2's code (`Deps` dataclass). `default_deps()` is wired at integration; tests use
`tests/fakes.py`. What P4 needs from P2 is in `P2_INTERFACE_REQUESTS.md`.

Sample request and response:
```json
POST /api/v1/deliveries   (Idempotency-Key: 11111111-1111-4111-8111-111111111111)
{ "allocation_id": "ALC-0001", "request_id": "REQ-0001", "depot_id": "DEP-0001", "volunteer_id": "USR-4001", "notes": "Gate B" }
-> 201 { "success": true, "message": "Success", "data": { "delivery_id": "DEL-0001", "status": "ASSIGNED", "items": [ ... ], ... } }
```

## analytics.py, analytics_handler.py
`GET /analytics/summary` and `GET /analytics/resources` (NGO, DONOR). Pure calculations in `analytics.py`.
Population rules (section 7.10 leaves these open):
- `requests.total`, `by_status`, `by_severity`: all requests, rejected included.
- `beneficiaries_total` and `requested/allocated/delivered`: non-rejected requests (same as `fulfillment_rate`).
- `by_status` maps list only statuses that occur; `fulfillment_rate` is rounded to 4 decimals; `/resources` always returns 3 rows in enum order.

```json
{ "requests": { "total": 4, "by_status": { "APPROVED": 1, "FULFILLED": 1 }, "by_severity": { "HIGH": 1, "CRITICAL": 1 } },
  "beneficiaries_total": 60, "deliveries": { "total": 3, "by_status": { "DELIVERED": 1 } },
  "fulfillment_rate": 0.7121, "inventory_totals": { "BLANKETS": 80, "FOOD": 20 } }
```

## map_handler.py
`GET /map/markers?kind=&severity=&status=` for all four roles. NGO: everything. REQUESTER: own requests + depots.
VOLUNTEER: own deliveries + depots. DONOR: depots only. Delivery markers sit at the drop point and take severity from the request.
Entities without valid coordinates are omitted, never guessed. Markers contain no names, descriptions or contact details.

## http_utils.py
Shared `endpoint` wrapper (deps, caller, `RuleError` to error envelope) and `require_role`.

## demo_data.py, seed_store.py and scripts/seed_demo_data.py
`demo_data.py` builds the dataset as pure data (all of it is DEMO DATA). Two profiles:
- **default**: exactly architecture 11.4 (3 depots, 9 inventory records, 8 requests). Keeps E2E-08 valid.
- **`--with-deliveries`**: adds committed allocation `ALC-0001` (uses all 90 blankets and 50 clothes; REQ-0004 blankets and
  REQ-0008 clothes stay partly unmet), 3 donations, 7 deliveries covering every status (3 DELIVERED), matching request and stock
  bookkeeping per D1, and an audit trail. For map and dashboard demos only.

`seed_store.py` writes it: `MemoryStore` (tests, dry run) or `DynamoStore` (boto3). Re-running is safe: existing rows are never
overwritten and counters only go up. `--reset` needs `--yes` and refuses table names containing "prod".

```bash
python scripts/seed_demo_data.py --dry-run                 # check only, writes nothing
python scripts/seed_demo_data.py                           # seed dev stack
python scripts/seed_demo_data.py --reset --yes --with-deliveries
python scripts/seed_demo_data.py --export-fixtures frontend/src/maps/fixtures   # regenerate map fixtures from the same data
```
Needs env vars `REQUESTS_TABLE`, `DONATIONS_TABLE`, `INVENTORY_TABLE`, `ALLOCATIONS_TABLE`, `DELIVERIES_TABLE`, `AUDIT_TABLE`,
`IDEMPOTENCY_TABLE`, `COUNTERS_TABLE` (plus normal AWS credentials and `AWS_REGION`) unless `--dry-run`.

Demo proof keys such as `proof/USR-4001/demo-DEL-0001.jpg` are placeholders: no object exists in S3, so a presigned URL for them will 404.

## Run the tests
```bash
cd backend
python -m pytest operations/tests -q

Expected: `266 passed`.
```
`common/enums.py` here is a temporary stub; P2's generated file replaces it.

## E2E script (step 6)

`scripts/e2e.py` runs E2E-01..17 against a deployed stack (stdlib only, prints PASS / PARTIAL / FAIL / SKIP / MANUAL per case, exit 0 if no FAIL, 1 if any FAIL, 2 if it could not start).

Run it every evening before the 20:00 integration. The cases write data, so reseed first:

```
python scripts/seed_demo_data.py --reset --yes
python scripts/e2e.py --base-url https://YOUR-API-URL --access-code YOUR-CODE
```

Extra flags: `--only E2E-02,E2E-15`, `--list`, `--json out.json`, `--verbose`, `--milp-off` (E2E-09, backend started with MILP unavailable), `--bedrock-broken` (E2E-04, Bedrock disabled). On a dirty stack E2E-08 and E2E-09 are SKIPped. E2E-01, 03, 04 and 17 have manual UI parts.

The script is tested against an in-process fake API (`operations/tests/fake_stack.py`), not yet against real AWS.
