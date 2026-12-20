# Integration notes

## Frontend
- Mock data: contracts/examples/*.json (`<endpoint>.request.json` / `.response.json`).
- Enums: frontend/src/constants/enums.js (generated).
- Login is `{account_id, access_code}`. Demo accounts: USR-1001, USR-1002 (requester), USR-2001
  (donor), USR-3001 (NGO), USR-4001, USR-4002 (volunteer).
- Local API: see README.md.

## AI-Allocation
    from common import repo
    repo.list_requests_by_status(["APPROVED", "PARTIALLY_FULFILLED"]) -> list[dict]
    repo.list_inventory() -> list[dict]

- Schemas: contracts/allocation.input.schema.json and allocation.output.schema.json.
- Commit calls `allocation.validator.validate_lines(lines, requests, inventory)` as soon as that module exists.
- Deliver `ai/handler.py` and `allocation/handler.py` exposing `handler`; Backend then changes the
  template's `common.stub.handler` entries.

## Maps-Ops
    from common.auth import require_roles          # function receives (event, user)
    from common.router import router               # router({"GET /api/v1/deliveries/{id}": fn})
    from common.validation import parse_body, check_id
    from common.responses import success
    from common.errors import NotFound, InvalidTransition, AlreadyExists
    from common import repo, idempotency, audit
    # path values: event["path_params"]["id"]

    repo.get_allocation(id) / get_delivery(id) / list_deliveries(volunteer_id=None)
    repo.new_delivery_put(delivery)
    repo.update_delivery(delivery, expected_status, extra=[audit.entry(...)])
    repo.record_delivery_tx(delivery_id, actor, proof_key, notes="")   # check ownership and proof prefix first
    repo.delivery_lock_put(delivery)   # add to the create puts for ALREADY_EXISTS
    from common.storage import view_url   # view_url(key) for proof_url

    # create with Idempotency-Key:
    idempotency.create(event, user, body,
        lambda: (delivery, "Delivery assigned",
                 [repo.new_delivery_put(delivery), repo.delivery_lock_put(delivery), audit_put]))

- IDs: `from common.ids import next_id`; `next_id("DEL")`.
- Deliver one `operations/handler.py` exposing `handler` (one Lambda, decision D7).

## Spec issues to settle (section 12.4)
1. Section 14 gives the Ai Lambda no DynamoDB access, but 10.3 requires it to write audit events.
   The template grants PutItem on audit and UpdateItem on counters (for AUD ids).
2. Section 14 lists SSM read only for Core, but every Lambda verifies the JWT. The template grants
   all four read access to the JWT secret; only Core can read the access code.
3. Section 7.5 gives no length limit for a request description. Used 10 to 2000, as in 7.4.
4. Added common/store.py, idempotency.py, router.py, storage.py, timeutil.py and stub.py beside
   the files listed in section 4.
5. E2E-11: commit is stateless (D4), so repeating a partly filled plan with a new key can succeed
   again if the request still needs that much and stock remains. It can never exceed the requested
   quantity or the stock. Reusing the same Idempotency-Key is always safe.
6. Maps-Ops' seed script must create INV-0001..INV-0009 with the fields in contracts/examples/inventory.get.
   Donations return NOT_FOUND until those records exist.
7. Integrated by Backend: Maps-Ops' `operations.deps.default_deps()` now calls `common/ops_adapter.py`
   (one-line change in a Maps-Ops file, please accept it). `common/enums.py` also exports upper-case
   aliases (`ROLE = Role`, ...) because operations/ imports them that way.
8. AI-Allocation's `ai/audit_log.py` writes audit events with `store().transact`; the AI Lambda has the two
   permissions that needs (PutItem on audit, UpdateItem on counters).
9. SciPy: `scripts/build_scipy_layer.py` builds `layers/scipy/` (176 MB unzipped) and only the
   Allocation Lambda uses it. If the layer is missing, `sam build` fails.
10. The Operations Lambda routes live in `core/ops_handler.py`; add new operations routes there.
