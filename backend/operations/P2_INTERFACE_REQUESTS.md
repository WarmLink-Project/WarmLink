# Requests from Person 4 to Person 2 (interface issue)

Per the preamble rule 1, these are signatures P4 needs. P4 does not edit `common/`.
All P2 touchpoints are isolated in `backend/operations/deps.py` (`Deps` dataclass), so if your real
names differ, only `default_deps()` changes. Tell me the real names and I will wire it.

## 1. Auth and responses
| Need | Shape |
|---|---|
| Caller from event | `event -> {"user_id": "USR-4001", "role": "VOLUNTEER"}`; bad/missing JWT -> `UNAUTHENTICATED` |
| Success envelope | `ok(data, status=200)` -> Lambda proxy response (section 7.1) |
| Error envelope | `error(code, message, details=None)` -> proxy response with the HTTP status from section 7.1 |

P4 handlers return `deps.error(...)` for every business error and let unexpected exceptions reach your
wrapper (`INTERNAL_ERROR`). P4 also checks roles itself, so `@require_roles` is welcome but not relied on.

## 2. Reads
- `get_allocation(allocation_id) -> Allocation | None`
- `get_request(request_id) -> Request | None`
- `get_depot(depot_id) -> {"depot_id", "name", "lat", "lng"} | None` (from `common/depots.py`)
- `get_user(user_id) -> {"user_id", "name", "role", ...} | None` (from `common/demo_users.py`)
- `get_delivery(delivery_id) -> Delivery | None`
- `list_deliveries(status=None, volunteer_id=None, limit=50) -> [Delivery]` (GSI `volunteer-index` when `volunteer_id` is set, else Scan; D12)
- `find_delivery(allocation_id, request_id, depot_id) -> Delivery | None` (Scan is fine at demo scale)
- `idempotency_get(user_id, key) -> {"request_hash", "response": {"status", "data"}} | None`
- `presign_get(s3_key) -> url | None` (15 minutes)
- `next_id("DEL") -> "DEL-0001"`, `now() -> ISO-8601 UTC`
- `make_audit(actor, action, entity_type, entity_id, details) -> AuditEvent dict` (builds, does not persist)

### Added in step 4 (analytics and map)
- `list_requests() -> [Request]` (all statuses, Scan), `list_inventory() -> [Inventory]`, `list_donations() -> [Donation]`,
  `list_depots() -> [{"depot_id","name","lat","lng"}]`.
- `list_deliveries(..., limit=1000)` is also called with a high limit by analytics and the map (repo-level, not the API's 100 cap).

## 3. Writes (each one DynamoDB transaction)
- `create_delivery(delivery, audit, idem)`: put delivery with `attribute_not_exists(delivery_id)`, put audit, put idempotency
  record `idem = {"user_id", "key", "request_hash", "response": {"status": 201, "data": delivery}}` (24 h TTL). Raise `RepoDuplicate` on condition failure.
- `update_delivery_status(delivery, expected_status, audit)`: replace the delivery only if stored `status == expected_status`,
  put audit. Raise `RepoConflict` on condition failure.
- `record_delivery_tx(delivery, expected_status, request_id, items, audit)`: delivery -> DELIVERED (conditional on
  `expected_status`), request items `quantity_delivered += items[].quantity` with `version = :v`, request -> `FULFILLED` when every
  item has `quantity_delivered == quantity_requested`, put audit. Raise `RepoConflict` (delivery status) or `RepoStaleVersion` (request version).

Exceptions `RepoConflict`, `RepoDuplicate`, `RepoStaleVersion` are defined in `operations/deps.py`; import them from there
or raise your own and I will map them in `default_deps()`.

## 4. Enums
`common/enums.py` must expose one class per enum with attribute name equal to value, for example `DELIVERY_STATUS.ASSIGNED == "ASSIGNED"`,
plus `ROLE`, `AUDIT_ACTION` (with `DELIVERY_ASSIGNED`, `DELIVERY_STATUS_CHANGED`).

## 5. Spec notes
- `STALE_VERSION` on `PATCH /deliveries/{id}/status` can only come from the request `version` check inside `record_delivery_tx`.
- A failed delivery-status condition is reported as `INVALID_TRANSITION` (a concurrent update made the move invalid).
- DynamoDB indexes P4 relies on: `warmlink-deliveries` GSI `volunteer-index` (already in section 6.4). No other indexes needed.

## 6. Seed script (step 5): please confirm
- **Table env vars** are `REQUESTS_TABLE`, `DONATIONS_TABLE`, `INVENTORY_TABLE`, `ALLOCATIONS_TABLE`, `DELIVERIES_TABLE`, `AUDIT_TABLE`,
  `IDEMPOTENCY_TABLE`, `COUNTERS_TABLE` (pattern `<LOGICAL NAME>_TABLE`). Section 6.4 only says "REQUESTS_TABLE, ...".
- **Partition keys** used: `request_id`, `donation_id`, `inventory_id`, `allocation_id`, `delivery_id`, `audit_id`, `idem_key`, and `name` for counters.
- **Counters table shape** (ASSUMPTION): item `{"name": "REQ", "value": 8}` where `value` is the last issued number, so the next
  `ADD` returns 9. The seed raises each counter to at least the highest seeded ID (REQ 8, INV 9, DEP 3; demo profile also DON, ALC, DEL, AUD).
  If your attribute is not `value`, change `COUNTER_VALUE_ATTR` in `operations/seed_store.py` (one line).
- **Floats**: the seed converts lat/lng and scores to `Decimal` before writing. Your repo reads will return `Decimal`; convert to float
  or int in responses.
- The seed writes the same entity shapes as section 6.3 (no `image_urls`, `proof_url`); it does not go through your handlers.
