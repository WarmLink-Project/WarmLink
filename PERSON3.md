# For Person 3: allocation contracts and validation (from P2)

Copy these paths into the repo root. Please do not edit `contracts/` or `backend/common/`;
send P2 the exact change you need (spec section 12.4). Install: `pip install -r backend/requirements.txt`.
Run from `backend/`.

## Schemas
- `contracts/common.schema.json`
- `contracts/allocation.input.schema.json`
- `contracts/allocation.output.schema.json` (written from the section 8.4 example; `generated_at` is
  optional and added by your simulate handler, not the engine)

`backend/common/schemas/` holds generated copies for Lambda.

## Validation interface (exists now)

    from common.validation import validate
    from common.errors import ValidationFailed

    validate(data, "allocation.input.schema.json")    # returns data, or raises ValidationFailed

`ValidationFailed.details` is up to 5 `{"field": ..., "issue": ...}` entries. In the engine:

    class AllocationInputError(Exception):
        pass

    try:
        validate(payload, "allocation.input.schema.json")
    except ValidationFailed as exc:
        raise AllocationInputError(exc.details) from None

It reads only the bundled schema files. No boto3, no network. Use the output schema in your tests.

## Things that will catch you out
- `location` allows only `lat` and `lng`. Stored requests also have `address` and `area_label`,
  so your adapter must drop them.
- `date-time` format is NOT enforced. Parse `now` and `approved_at` yourself and raise
  `AllocationInputError` if that fails.
- Schema `default` values are not filled in. Apply the config defaults (5, 50, 50) in your code.
- `5.0` passes as an integer. Convert with `int()`.
- Send only items with `quantity_remaining` >= 1. A request left with no items should be skipped.

## Data and commit
    from common import repo
    repo.list_requests_by_status(["APPROVED", "PARTIALLY_FULFILLED"])
    repo.list_inventory()

Commit calls `allocation.validator.validate_lines(lines, requests, inventory) -> list[str]` once
that file exists. `lines` are commit lines; `requests` are full stored requests whose items hold
only `resource_type` and `quantity_remaining` (which can be 0); `inventory` is full records.

The simulate body `{solver_mode, request_ids?}` has no schema file. Validate it in your handler with
`common.validation.parse_body(event, <dict schema>)`. Examples: `contracts/examples/allocations.simulate.*`.
