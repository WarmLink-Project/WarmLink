# WarmLink — Master Architecture & Integration Specification

Version 1.0 · Frozen on Day 1 (Thu 17 Dec 2026) · Single source of truth for all four developers

> Anything in this document can only change through the change process in §12. If code and this document disagree, this document wins until the change process says otherwise.

## 1. Project overview

### 1.1 What WarmLink is

WarmLink is a winter-relief coordination platform on AWS. Requesters ask for blankets, winter clothes and food. Donors add stock. NGOs verify requests, review allocations and manage inventory. Volunteers deliver and upload proof.

### 1.2 Roles

| Role | Can do |
|---|---|
| REQUESTER | Upload evidence, run AI extraction, submit and track own requests |
| DONOR | Submit donations, see own donations and public inventory totals |
| NGO | Verify or reject requests, simulate and commit allocations, assign deliveries, see everything |
| VOLUNTEER | See own deliveries, update delivery status, upload proof |

### 1.3 Core workflow (the one flow we must demo end to end)

1. Requester uploads image evidence (presigned S3 upload) and types a description.
2. `POST /ai/extract` returns structured fields from Bedrock (or the fallback).
3. Requester reviews and edits the fields, then submits `POST /requests`. Status = `PENDING_VERIFICATION`.
4. NGO verifies (`APPROVED`) or rejects (`REJECTED`) via `PATCH /requests/{id}/verification`. AI never does this.
5. NGO runs `POST /allocations/simulate`. Nothing is written.
6. NGO reviews, optionally trims lines, and calls `POST /allocations/commit`. Inventory is decremented atomically.
7. NGO assigns volunteers via `POST /deliveries`.
8. Volunteer moves the delivery `ASSIGNED → ACCEPTED → PICKED_UP → IN_TRANSIT → DELIVERED`, with proof at the last step.
9. Request moves to `FULFILLED` when everything requested has been delivered.
10. Analytics and map update from the same data.

### 1.4 MVP scope

In scope: the flow above, four role dashboards, map, analytics, audit log, mock mode for every frontend screen.

Out of scope: Cognito, SNS, EventBridge, Step Functions (optional only after Day 3), payments, real-time push, multi-language UI (the AI accepts a `language` field, the UI is English only).

### 1.5 Decisions that remove ambiguity in the brief

These are binding. Each one closes a gap that would otherwise cause integration conflicts.

| # | Decision |
|---|---|
| D1 | **Request status meanings.** `PENDING_VERIFICATION` = submitted. `REJECTED` = NGO refused (terminal). `APPROVED` = verified, nothing allocated yet. `ALLOCATED` = every requested quantity is committed to an allocation, not all delivered. `PARTIALLY_FULFILLED` = some, but not all, requested quantity is committed or delivered; it stays eligible for the next simulation for its remaining quantity. `FULFILLED` = all requested quantity delivered. `COMPLETED` = reserved in the enum for post-MVP requester confirmation; the MVP never sets it. |
| D2 | **Inventory granularity.** One inventory record per (resource type, depot). Three fixed depots × three resources = nine records `INV-0001..INV-0009`, created by the seed script. |
| D3 | **Donations** credit inventory immediately in one DynamoDB transaction (demo simplification: status `RECEIVED`). There is no pledge/receive step in the MVP. |
| D4 | **Commit is stateless.** Simulate stores nothing. Commit receives the reviewed `lines`, and the server re-validates every line against current request and inventory state. A client cannot commit more than is requested or in stock. |
| D5 | **Concurrency.** Inventory updates use `quantity_available >= :q`. Requests carry an integer `version`; updates use `version = :v` (optimistic locking). |
| D6 | **Idempotency.** `POST /requests`, `/donations`, `/allocations/commit` and `/deliveries` require the header `Idempotency-Key` (UUID). A repeat with the same key and same user returns the original response and writes nothing. Stored in the `Idempotency` table with a 24-hour TTL. |
| D7 | **Lambda layout.** Four Lambda functions (Core, Ai, Allocation, Operations), one per owner area, sharing `backend/common`. API Gateway has a hard 29-second limit, so Ai and Allocation Lambdas time out at 25 s and the MILP time limit is 5 s. |
| D8 | **Authentication.** `POST /auth/demo-login` with `account_id` + `access_code` returns an HS256 JWT valid for 2 hours. The Lambda decorator `@require_roles(...)` in `backend/common/auth.py` verifies it. No API Gateway authorizer. |
| D9 | **Analytics ownership.** Maps-Ops owns analytics and map computation (`backend/operations/analytics.py`). Backend owns the table definitions and the repository functions they read from. |
| D10 | **One enum source.** `contracts/enums.json` is the only definition. `scripts/gen_enums.py` generates `frontend/src/constants/enums.js` and `backend/common/enums.py`. Nobody edits generated files by hand. |
| D11 | **Bedrock model** is read from the env var `BEDROCK_MODEL_ID`. Never hard-coded. The team picks the model in the console on Day 1 and shares the ID. |
| D12 | **No pagination in the MVP.** List endpoints accept `limit` (default 50, max 100) and simple filters. Data volume is under 500 items. DynamoDB `Scan` is acceptable for demo scale. |
| D13 | **Formats.** Timestamps are ISO-8601 UTC strings. Coordinates are decimal degrees `{ "lat": number, "lng": number }`. Quantities are positive integers. |
| D14 | **IDs** use a 4-digit zero-padded counter generated by an atomic DynamoDB counter (`Counters` table). Two additions to the brief’s list: `DEP-XXXX` (depot) and `AUD-XXXX` (audit event). |

## 2. Final technology stack

### 2.1 Agreed stack (unchanged)

| Layer | Technology |
|---|---|
| Frontend | React, Vite, JavaScript, Tailwind CSS, React Router, Recharts, Axios, React Leaflet, Lucide React |
| Backend | Python 3.12, AWS Lambda, API Gateway, DynamoDB, S3, Bedrock |
| Intelligence | Bedrock (extraction, explanation), weighted priority score, greedy allocation, optional MILP, hybrid with greedy fallback |
| Geography | Leaflet, OpenStreetMap tiles, fixed demo coordinates |
| Auth | Demo accounts, backend-issued JWT, role checks |
| Deployment | AWS SAM, Amplify Hosting |

### 2.2 Small additions (each justified)

| Addition | Why | Owner |
|---|---|---|
| `PyJWT` | Signing and verifying the demo JWT. Lightweight, standard. | Backend |
| `jsonschema` | Validate request bodies, AI output and engine input against `contracts/`. | Backend (shared) |
| SSM Parameter Store (SecureString) | Holds the JWT secret and demo access code. Avoids secrets in GitHub or plain env vars. Part of AWS, no new service to learn. | Backend |
| `scipy` (`scipy.optimize.milp`) in a Lambda layer | The optional MILP solver. If the import or solve fails, the engine falls back to greedy, so it can never block the demo. | AI-Allocation |
| `pytest` | Unit tests for engine and handlers. | all |

Bedrock is called with the `bedrock-runtime` Converse API through `boto3` (already in the Lambda runtime). No other AI libraries.

## 3. High-level architecture

```mermaid
flowchart LR
  FE["React + Vite SPA (Amplify Hosting)"]
  FE -->|"HTTPS /api/v1 + JWT"| APIGW["API Gateway"]
  APIGW --> CORE["Lambda Core: auth, requests, donations, inventory, uploads, allocations commit and read, audit"]
  APIGW --> AI["Lambda Ai: extract, explain"]
  APIGW --> ALLOC["Lambda Allocation: simulate"]
  APIGW --> OPS["Lambda Operations: deliveries, analytics, map"]
  CORE --> DDB[("DynamoDB")]
  OPS --> DDB
  ALLOC -->|"read via repo"| DDB
  CORE --> S3[("S3 private bucket")]
  OPS --> S3
  AI --> S3
  AI --> BR["Amazon Bedrock"]
  ALLOC -.->|"imports"| ENG["allocation engine (pure Python)"]
  CORE -.->|"imports for commit validation"| ENG
```

Rules the diagram implies:

- The frontend only talks to API Gateway.
- The allocation engine is pure Python. It imports no `boto3`, no repository, no frontend code. It takes a dict and returns a dict.
- Only the Core Lambda’s commit path changes inventory.
- Bedrock is only reachable from the Ai Lambda.
- The map is drawn from coordinates returned by `GET /map/markers`. The browser never geocodes.

## 4. Repository structure

```text
warmlink/
├── .github/CODEOWNERS
├── frontend/                      # Frontend (maps/ is Maps-Ops)
│   └── src/
│       ├── components/            # Frontend reusable UI
│       ├── pages/                 # Frontend role dashboards
│       ├── layouts/               # Frontend
│       ├── services/              # Frontend api adapters: realApi.js, mockApi.js, index.js
│       ├── context/               # Frontend AuthContext
│       ├── hooks/                 # Frontend
│       ├── maps/                  # Maps-Ops Leaflet components
│       ├── constants/enums.js     # GENERATED
│       └── mocks/                 # Frontend loads contracts/examples/*.json
├── backend/
│   ├── common/                    # Backend: auth, responses, errors, ids, repo, audit, validation, config, depots
│   │   └── enums.py               # GENERATED
│   ├── core/                      # Backend: auth, requests, donations, inventory, uploads, allocations, audit handlers
│   ├── ai/                        # AI-Allocation: handler, bedrock_client, prompts, extraction, explanation, mock_responses
│   ├── allocation/                # AI-Allocation: handler, engine, scoring, greedy, milp, validator, cli, sample/, tests/
│   ├── operations/                # Maps-Ops: deliveries, analytics, map handlers + analytics.py, delivery_rules.py
│   ├── tests/                     # Backend API tests (pytest + moto optional)
│   └── requirements.txt
├── contracts/                     # FROZEN, change process only
│   ├── enums.json
│   ├── common.schema.json         # envelope, User, AuditEvent, shared types
│   ├── request.schema.json
│   ├── donation.schema.json
│   ├── allocation.input.schema.json
│   ├── allocation.output.schema.json
│   ├── ai.extraction.schema.json
│   ├── delivery.schema.json
│   └── examples/                  # one example JSON per endpoint, used by mocks and tests
├── infrastructure/                # Backend
│   ├── template.yaml
│   └── state-machine.asl.json     # optional, Day 4 only
├── scripts/
│   ├── seed_demo_data.py          # Maps-Ops writes data, Backend reviews table shapes
│   └── gen_enums.py               # Backend
├── docs/
│   ├── architecture.md            # this document
│   ├── api.md, integration.md, deployment.md
├── .env.example
├── .gitignore
└── README.md
```

### 4.1 Changes from your starting structure

| Change | Reason |
|---|---|
| Added `contracts/enums.json` and `scripts/gen_enums.py` | One enum definition, no drift between React, Lambda and the engine (D10). |
| Added `contracts/examples/` | Mocks, curl tests and unit tests all read the same example payloads. |
| Renamed `allocation.input.json` and `allocation.output.json` to `*.schema.json` | They are schemas, same as the others. Examples live in `examples/`. |
| `common.schema.json` also holds User and AuditEvent | Avoids two more files for two small entities. |
| Added `backend/allocation/handler.py` | Keeps the engine pure while giving AI-Allocation a Lambda entry point for simulate. |
| Added `backend/*/tests` and `backend/tests` | Each owner tests their own area. |
| Added `frontend/src/constants` and `frontend/src/mocks` | Generated enums, and mock data for the mock API mode. |
| Added `.github/CODEOWNERS` | Enforces file ownership on pull requests automatically. |
| Four Lambdas, not one per endpoint | Fewer SAM resources, still one deployable per owner area (D7). |

## 5. Four-person responsibility matrix

| Area | Owner | Consumes | Key files |
|---|---|---|---|
| React app, login, role navigation, dashboards, forms, tables, charts, API adapters, mock API | **Frontend** | All endpoints via `services/` | `frontend/src/**` except `maps/` |
| API Gateway, Lambda Core, DynamoDB tables, S3, auth, requests, donations, inventory, uploads, commit transaction, audit, SAM, secrets | **Backend** | Engine (import), Bedrock none | `backend/common`, `backend/core`, `infrastructure/**` |
| Bedrock extraction and explanation, JSON validation, scoring, greedy, MILP, hybrid, validator, engine tests, simulate handler | **AI-Allocation** | `repo.py` read functions from Backend | `backend/ai`, `backend/allocation` |
| Leaflet maps, deliveries API and status rules, volunteer workflow, proof, analytics and map endpoints, seed data, end-to-end tests, demo | **Maps-Ops** | `repo.py` from Backend, enums | `frontend/src/maps`, `backend/operations`, `scripts/seed_demo_data.py` |

Boundary rules that prevent overlap:

1. **Only Backend edits `infrastructure/template.yaml` and `backend/common/repo.py` internals.** Others request a table, index or repo function by opening an issue with the exact signature they need.
2. **AI-Allocation never imports `boto3` for DynamoDB.** The simulate handler calls `repo.list_approved_requests()` and `repo.list_inventory()` only.
3. **Maps-Ops gives Frontend map components, not pages.** Maps-Ops exports `<DeliveryMap />`, `<RequestsMap />` and `<ProofUpload />` from `frontend/src/maps`. Frontend places them inside pages.
4. **Frontend does not call `fetch`/Axios outside `services/`.** Pages call `api.requests.list()` and similar.
5. **Generated files are read-only for everyone.**

## 6. Common data models

### 6.1 Identifiers

`USR-XXXX`, `REQ-XXXX`, `DON-XXXX`, `INV-XXXX`, `ALC-XXXX`, `DEL-XXXX`, `DEP-XXXX`, `AUD-XXXX`. Regex: `^(USR|REQ|DON|INV|ALC|DEL|DEP|AUD)-[0-9]{4}$`.

### 6.2 Enums (`contracts/enums.json`)

| Enum | Values |
|---|---|
| `ROLE` | `REQUESTER`, `DONOR`, `NGO`, `VOLUNTEER` |
| `REQUEST_STATUS` | `PENDING_VERIFICATION`, `REJECTED`, `APPROVED`, `ALLOCATED`, `PARTIALLY_FULFILLED`, `FULFILLED`, `COMPLETED` |
| `DELIVERY_STATUS` | `ASSIGNED`, `ACCEPTED`, `PICKED_UP`, `IN_TRANSIT`, `DELIVERED` |
| `RESOURCE_TYPE` | `BLANKETS`, `WINTER_CLOTHES`, `FOOD` |
| `SEVERITY` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `VULNERABLE_GROUP` | `CHILDREN`, `ELDERLY`, `PREGNANT`, `DISABLED`, `HOMELESS` |
| `SOLVER_MODE` | `GREEDY`, `MILP`, `HYBRID` |
| `SOLVER_USED` | `GREEDY`, `MILP` |
| `VERIFICATION_DECISION` | `APPROVE`, `REJECT` |
| `DONATION_STATUS` | `RECEIVED` |
| `ALLOCATION_STATUS` | `COMMITTED` |
| `AUDIT_ACTION` | `REQUEST_CREATED`, `REQUEST_APPROVED`, `REQUEST_REJECTED`, `DONATION_CREATED`, `ALLOCATION_COMMITTED`, `DELIVERY_ASSIGNED`, `DELIVERY_STATUS_CHANGED`, `AI_EXTRACTION_RUN`, `AI_FALLBACK_USED` |

Allowed delivery transitions: `ASSIGNED→ACCEPTED→PICKED_UP→IN_TRANSIT→DELIVERED`. No skipping, no going back.

### 6.3 Entities

All entities include `created_at`. Mutable ones also include `updated_at`.

**User** — `user_id`, `name`, `role`, `organization` (nullable), `created_at`. Demo users are hard-coded in `backend/common/demo_users.py` (no table). IDs: `USR-1001`, `USR-1002` requesters; `USR-2001` donor; `USR-3001` NGO; `USR-4001`, `USR-4002` volunteers.

**Request** — `request_id`, `requester_id`, `description`, `language`, `location` {`lat`,`lng`,`address`,`area_label`}, `beneficiaries` (int ≥ 1), `vulnerable_groups` (list of `VULNERABLE_GROUP`), `severity`, `items` (list of {`resource_type`, `quantity_requested`, `quantity_allocated`, `quantity_delivered`}), `image_keys` (S3 keys), `ai_extraction` (the stored AI output or null), `status`, `verification` {`decision`,`verified_by`,`reason`,`decided_at`} or null, `approved_at` (nullable), `version`, `created_at`, `updated_at`.

**Donation** — `donation_id`, `donor_id`, `depot_id`, `items` (list of {`resource_type`, `quantity`}), `note`, `status`, `created_at`.

**Inventory** — `inventory_id`, `resource_type`, `depot_id`, `depot_name`, `location` {`lat`,`lng`}, `quantity_available`, `version`, `updated_at`.

**Allocation** — `allocation_id`, `created_by`, `solver_used`, `fallback_used`, `status`, `lines` (list of {`request_id`, `resource_type`, `inventory_id`, `depot_id`, `quantity`, `priority_score`, `explanation` or null}), `created_at`.

**Delivery** — `delivery_id`, `allocation_id`, `request_id`, `volunteer_id`, `depot_id`, `pickup_location` {`lat`,`lng`}, `drop_location` {`lat`,`lng`,`address`}, `items` (list of {`resource_type`, `quantity`}), `status`, `status_history` (list of {`status`,`at`,`by`}), `proof` ({`s3_key`,`uploaded_at`} or null), `notes`, `created_at`, `updated_at`.

**AuditEvent** — `audit_id`, `actor_id`, `actor_role`, `action`, `entity_type`, `entity_id`, `details` (object), `created_at`.

### 6.4 DynamoDB tables (owned by Backend)

| Table | Partition key | Indexes | Notes |
|---|---|---|---|
| `warmlink-requests` | `request_id` | GSI `status-index` on `status` | `version` for optimistic locking |
| `warmlink-donations` | `donation_id` | GSI `donor-index` on `donor_id` | |
| `warmlink-inventory` | `inventory_id` | none | conditional decrement |
| `warmlink-allocations` | `allocation_id` | none | |
| `warmlink-deliveries` | `delivery_id` | GSI `volunteer-index` on `volunteer_id` | |
| `warmlink-audit` | `audit_id` | none | |
| `warmlink-idempotency` | `idem_key` (`{user_id}#{key}`) | TTL on `expires_at` | stores response body |
| `warmlink-counters` | `name` | none | atomic `ADD` for ID generation |

Table names come from env vars (`REQUESTS_TABLE`, ...). Code never hard-codes them.

## 7. Complete API contract

### 7.1 Conventions (apply to every endpoint)

- Base path `/api/v1`. All bodies are JSON, `Content-Type: application/json`.
- Auth header: `Authorization: Bearer <jwt>` on everything except `POST /auth/demo-login`.
- `Idempotency-Key: <uuid>` is **required** on `POST /requests`, `/donations`, `/allocations/commit`, `/deliveries` (D6).
- Success: `{ "success": true, "data": {...}, "message": "Success" }`. Create endpoints return HTTP 201, all others 200.
- Error: `{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "...", "details": [ { "field": "items[0].quantity", "issue": "must be >= 1" } ] } }`. `details` is optional; it is the only addition to the brief's error shape.
- Lists return `data: { "items": [...], "count": n }` and accept `limit` (1–100, default 50).
- CORS: API Gateway allows the Amplify domain and `http://localhost:5173`, headers `Authorization, Content-Type, Idempotency-Key`.

| Error code | HTTP | Meaning |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Body, query or path failed validation |
| `IDEMPOTENCY_KEY_REQUIRED` | 400 | Missing header on a create endpoint |
| `UNAUTHENTICATED` | 401 | Missing, expired or invalid JWT, or bad demo login |
| `FORBIDDEN` | 403 | Role not allowed, or resource belongs to someone else |
| `NOT_FOUND` | 404 | Entity does not exist |
| `INVALID_STATE` | 409 | Entity is not in a status that allows this action |
| `INVALID_TRANSITION` | 409 | Delivery status skipped or reversed |
| `STALE_VERSION` | 409 | `version` mismatch (optimistic lock) |
| `INSUFFICIENT_INVENTORY` | 409 | A commit line exceeds current stock |
| `ALREADY_EXISTS` | 409 | Duplicate delivery for the same allocation, request and depot |
| `INTERNAL_ERROR` | 500 | Unexpected failure; message is generic, details go to CloudWatch |

Bedrock failure is **not** an error. `/ai/*` returns 200 with `source: "FALLBACK"` or `"TEMPLATE"`.

### 7.2 Authentication (owner: Backend)

**POST /auth/demo-login** · public
- Request: `{ "account_id": "USR-3001", "access_code": "string" }`
- Response `data`: `{ "token": "<jwt>", "expires_in": 7200, "user": User }`
- Validation: `account_id` matches a demo user; `access_code` equals the SSM-stored demo code.
- Errors: `VALIDATION_ERROR`, `UNAUTHENTICATED`

**GET /auth/me** · any authenticated role
- Response `data`: `{ "user": User }`
- Errors: `UNAUTHENTICATED`

JWT claims: `sub` (user_id), `role`, `iat`, `exp`. Algorithm HS256.

### 7.3 Uploads (owner: Backend)

**POST /uploads/presign** · REQUESTER (evidence), VOLUNTEER (proof)
- Request: `{ "purpose": "REQUEST_EVIDENCE", "content_type": "image/jpeg", "file_name": "roof.jpg" }` (`purpose` is `REQUEST_EVIDENCE` or `DELIVERY_PROOF`)
- Response `data`: `{ "upload_url": "https://...", "fields": { ... }, "s3_key": "evidence/USR-1001/<uuid>.jpg", "expires_in": 300 }`. This is an S3 presigned **POST**: the client sends `multipart/form-data` with `fields` first, then the `file` field.
- Validation: `content_type` in `image/jpeg`, `image/png`, `image/webp`; REQUESTER may only use `REQUEST_EVIDENCE`, VOLUNTEER only `DELIVERY_PROOF`; the signed policy limits size to 1 byte–5 MB.
- Keys: `evidence/{user_id}/{uuid}.{ext}` and `proof/{user_id}/{uuid}.{ext}`.
- Errors: `VALIDATION_ERROR`, `FORBIDDEN`
- Reading images: Request and Delivery responses include short-lived presigned GET URLs (`image_urls`, `proof_url`, 15 minutes). The bucket stays private.

### 7.4 AI (owner: AI-Allocation)

**POST /ai/extract** · REQUESTER, NGO
- Request: `{ "description": "string", "language": "en", "image_keys": ["evidence/USR-1001/abc.jpg"] }`
- Response `data`: `{ "extraction": AiExtraction, "source": "BEDROCK" }` where `source` is `BEDROCK`, `FALLBACK`, or `MOCK` (only when `AI_MODE=mock`).
- `AiExtraction`: `{ "beneficiaries": 12, "items": [ { "resource_type": "BLANKETS", "quantity": 15 } ], "vulnerable_groups": ["CHILDREN"], "severity": "HIGH", "confidence": 0.82, "requires_human_verification": false, "summary": "string" }`
- Validation: `description` 10–2000 chars; `language` is a 2-letter code; 0–3 `image_keys`, each under the caller's own `evidence/{user_id}/` prefix.
- Fallback output: `beneficiaries: null`, `items: []`, `severity: "MEDIUM"`, `confidence: 0`, `requires_human_verification: true`. The requester fills the form manually.
- `requires_human_verification` is forced to `true` when `confidence < 0.7` or the model output fails schema validation. The UI always shows the review step regardless.
- Errors: `VALIDATION_ERROR`, `FORBIDDEN`

**POST /ai/explain-allocation** · NGO
- Request: `{ "request_id": "REQ-0001", "resource_type": "BLANKETS", "priority_score": 78.5, "requested_quantity": 20, "allocated_quantity": 12, "available_quantity": 12, "solver_used": "MILP" }`
- Response `data`: `{ "explanation": "string (max 400 chars)", "source": "BEDROCK" }` where `source` is `BEDROCK` or `TEMPLATE`.
- Validation: quantities are integers ≥ 0 and `allocated_quantity <= requested_quantity`.
- Errors: `VALIDATION_ERROR`

### 7.5 Requests (owner: Backend)

**POST /requests** · REQUESTER · needs `Idempotency-Key`
- Request: `{ "description": "...", "language": "en", "location": { "lat": 28.6315, "lng": 77.2167, "address": "...", "area_label": "Connaught Place" }, "beneficiaries": 12, "vulnerable_groups": ["CHILDREN"], "severity": "HIGH", "items": [ { "resource_type": "BLANKETS", "quantity_requested": 15 } ], "image_keys": [], "ai_extraction": null }`
- Response `data`: Request, HTTP 201, `status: "PENDING_VERIFICATION"`, `version: 1`.
- Validation: `lat` −90..90, `lng` −180..180; `beneficiaries` 1..10000; 1–3 items with distinct `resource_type`, `quantity_requested` 1..10000; `image_keys` under caller's `evidence/` prefix; enums from §6.2.
- Errors: `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`

**GET /requests** · REQUESTER (own only), NGO (all)
- Query: `status`, `severity`, `limit`
- Response `data`: `{ "items": [Request], "count": n }`
- Errors: `FORBIDDEN` (DONOR, VOLUNTEER)

**GET /requests/{id}** · REQUESTER (own), NGO
- Response `data`: Request plus `image_urls` (presigned GET list).
- Errors: `NOT_FOUND`, `FORBIDDEN`

**PATCH /requests/{id}/verification** · NGO
- Request: `{ "decision": "APPROVE", "reason": "Verified by field visit", "severity": "CRITICAL", "version": 1 }` (`severity` optional override; `reason` required for `REJECT`)
- Response `data`: updated Request. `APPROVE` sets `status: APPROVED` and `approved_at`; `REJECT` sets `REJECTED`.
- Validation: `reason` 3–500 chars for `REJECT`; request must be `PENDING_VERIFICATION`.
- Errors: `VALIDATION_ERROR`, `NOT_FOUND`, `INVALID_STATE`, `STALE_VERSION`

### 7.6 Donations (owner: Backend)

**POST /donations** · DONOR · needs `Idempotency-Key`
- Request: `{ "depot_id": "DEP-0001", "items": [ { "resource_type": "BLANKETS", "quantity": 50 } ], "note": "" }`
- Response `data`: Donation, HTTP 201, `status: "RECEIVED"`. One transaction writes the donation and adds the quantities to the matching inventory records.
- Validation: `depot_id` exists; 1–3 distinct items; `quantity` 1..100000; `note` max 300 chars.
- Errors: `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`, `NOT_FOUND` (depot)

**GET /donations** · DONOR (own), NGO (all)
- Response `data`: `{ "items": [Donation], "count": n }`

### 7.7 Inventory (owner: Backend)

**GET /inventory** · NGO, DONOR
- Response `data`: `{ "items": [Inventory], "totals": { "BLANKETS": 120, "WINTER_CLOTHES": 80, "FOOD": 200 }, "count": 9 }`

**GET /inventory/{id}** · NGO, DONOR
- Response `data`: Inventory. Errors: `NOT_FOUND`.

### 7.8 Allocation (simulate: AI-Allocation · commit and reads: Backend)

**POST /allocations/simulate** · NGO · **never writes to any table**
- Request: `{ "solver_mode": "HYBRID", "request_ids": ["REQ-0001"] }` (`request_ids` optional; default is every request in `APPROVED` or `PARTIALLY_FULFILLED`)
- Response `data`: engine output defined in §9 plus `generated_at`.
- Validation: `solver_mode` in `SOLVER_MODE`; listed requests must be in an eligible status.
- No eligible requests returns 200 with empty `allocations`.
- Errors: `VALIDATION_ERROR`, `INVALID_STATE`

**POST /allocations/commit** · NGO · needs `Idempotency-Key`
- Request: `{ "solver_used": "MILP", "fallback_used": false, "lines": [ { "request_id": "REQ-0001", "resource_type": "BLANKETS", "inventory_id": "INV-0001", "quantity": 12, "priority_score": 78.5, "explanation": null } ] }`
- Response `data`: Allocation, HTTP 201, `status: "COMMITTED"`.
- Validation: 1–40 lines; every request is `APPROVED` or `PARTIALLY_FULFILLED`; `resource_type` matches both the inventory record and a requested item; `quantity` ≤ requested − allocated for that item; the sum per `inventory_id` ≤ `quantity_available`.
- Transaction (all or nothing): conditional decrement per inventory record, versioned update per request (`quantity_allocated`, new status, `version + 1`), Allocation put, idempotency put, audit put.
- Status rule: request becomes `ALLOCATED` if every item has `quantity_allocated == quantity_requested`, else `PARTIALLY_FULFILLED`.
- Errors: `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`, `NOT_FOUND`, `INVALID_STATE`, `STALE_VERSION`, `INSUFFICIENT_INVENTORY`

**GET /allocations** · NGO
- Response `data`: `{ "items": [Allocation], "count": n }`

**GET /allocations/{id}** · NGO
- Response `data`: Allocation. Errors: `NOT_FOUND`.

### 7.9 Deliveries (owner: Maps-Ops; table and transaction helpers: Backend)

**POST /deliveries** · NGO · needs `Idempotency-Key`
- Request: `{ "allocation_id": "ALC-0001", "request_id": "REQ-0001", "depot_id": "DEP-0001", "volunteer_id": "USR-4001", "notes": "" }`
- Response `data`: Delivery, HTTP 201, `status: "ASSIGNED"`. `items` are built by the server from the allocation lines for that request and depot.
- Validation: allocation has at least one line for that request and depot; `volunteer_id` is a demo VOLUNTEER.
- Errors: `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`, `NOT_FOUND`, `ALREADY_EXISTS`

**GET /deliveries** · NGO (all), VOLUNTEER (own)
- Query: `status`, `volunteer_id` (NGO only), `limit`
- Response `data`: `{ "items": [Delivery], "count": n }`

**GET /deliveries/{id}** · NGO, VOLUNTEER (own)
- Response `data`: Delivery plus `proof_url` (presigned GET or null).
- Errors: `NOT_FOUND`, `FORBIDDEN`

**PATCH /deliveries/{id}/status** · VOLUNTEER (own)
- Request: `{ "status": "DELIVERED", "proof_key": "proof/USR-4001/abc.jpg", "notes": "Handed to family" }`
- Response `data`: updated Delivery.
- Validation: `status` must be the next value in the sequence; `proof_key` is required for `DELIVERED` and must sit under the caller's `proof/{user_id}/` prefix; write is conditional on the current status.
- On `DELIVERED`, Maps-Ops calls Backend's `repo.record_delivery_tx(...)`, which in one transaction updates the delivery, adds to `quantity_delivered` on the request items (versioned), and sets the request to `FULFILLED` when every item has `quantity_delivered == quantity_requested`.
- Errors: `VALIDATION_ERROR`, `NOT_FOUND`, `FORBIDDEN`, `INVALID_TRANSITION`, `STALE_VERSION`

### 7.10 Analytics, map and audit

**GET /analytics/summary** · NGO, DONOR · owner Maps-Ops
- Response `data`: `{ "requests": { "total": 8, "by_status": { "APPROVED": 2 }, "by_severity": { "HIGH": 3 } }, "beneficiaries_total": 96, "deliveries": { "total": 4, "by_status": { "DELIVERED": 1 } }, "fulfillment_rate": 0.42, "inventory_totals": { "BLANKETS": 120 } }`
- `fulfillment_rate` = total `quantity_delivered` ÷ total `quantity_requested` over non-rejected requests (0 if none).

**GET /analytics/resources** · NGO, DONOR · owner Maps-Ops
- Response `data`: `{ "resources": [ { "resource_type": "BLANKETS", "requested": 90, "allocated": 60, "delivered": 30, "available": 120, "donated": 200 } ] }` (one row per `RESOURCE_TYPE`).

**GET /map/markers** · NGO, VOLUNTEER, REQUESTER, DONOR · owner Maps-Ops
- Query: `kind` (`REQUEST`, `DEPOT`, `DELIVERY`), `severity`, `status`
- Response `data`: `{ "markers": [ { "marker_id": "REQ-0001", "kind": "REQUEST", "lat": 28.6315, "lng": 77.2167, "label": "12 people, HIGH", "severity": "HIGH", "status": "APPROVED", "ref_id": "REQ-0001" } ] }`
- Role filtering: NGO sees all; REQUESTER sees own requests and depots; VOLUNTEER sees own deliveries and depots; DONOR sees depots only.

**GET /audit** · NGO · owner Backend
- Query: `entity_id`, `action`, `limit`
- Response `data`: `{ "items": [AuditEvent], "count": n }`, newest first.

### 7.11 Endpoint ownership summary

| Owner | Endpoints |
|---|---|
| Backend | `/auth/*`, `/uploads/presign`, `/requests*`, `/donations*`, `/inventory*`, `/allocations/commit`, `GET /allocations*`, `/audit` |
| AI-Allocation | `/ai/*`, `/allocations/simulate` |
| Maps-Ops | `/deliveries*`, `/analytics/*`, `/map/markers` |
| Frontend | Consumes all; owns none |

## 8. JSON schemas and example payloads

All schemas use JSON Schema draft 2020-12 and live in `contracts/`. Enum arrays inside schemas must equal `contracts/enums.json`; `python scripts/gen_enums.py --check` fails if they drift. Run it before every pull request.

### 8.1 `common.schema.json` (shared definitions)

```json
{"$schema":"https://json-schema.org/draft/2020-12/schema","$id":"common.schema.json",
 "$defs":{
  "id":{"type":"string","pattern":"^(USR|REQ|DON|INV|ALC|DEL|DEP|AUD)-[0-9]{4}$"},
  "latLng":{"type":"object","required":["lat","lng"],"additionalProperties":false,
    "properties":{"lat":{"type":"number","minimum":-90,"maximum":90},"lng":{"type":"number","minimum":-180,"maximum":180}}},
  "quantity":{"type":"integer","minimum":1,"maximum":100000},
  "resourceType":{"enum":["BLANKETS","WINTER_CLOTHES","FOOD"]},
  "severity":{"enum":["LOW","MEDIUM","HIGH","CRITICAL"]},
  "vulnerableGroup":{"enum":["CHILDREN","ELDERLY","PREGNANT","DISABLED","HOMELESS"]},
  "timestamp":{"type":"string","format":"date-time"}}}
```

The same file also defines `User`, `AuditEvent`, `SuccessEnvelope` and `ErrorEnvelope` from §6.3 and §7.1.

### 8.2 `ai.extraction.schema.json`

```json
{"type":"object","additionalProperties":false,
 "required":["beneficiaries","items","vulnerable_groups","severity","confidence","requires_human_verification","summary"],
 "properties":{
  "beneficiaries":{"type":["integer","null"],"minimum":1,"maximum":10000},
  "items":{"type":"array","maxItems":3,"items":{"type":"object","required":["resource_type","quantity"],
     "properties":{"resource_type":{"$ref":"common.schema.json#/$defs/resourceType"},"quantity":{"$ref":"common.schema.json#/$defs/quantity"}}}},
  "vulnerable_groups":{"type":"array","uniqueItems":true,"items":{"$ref":"common.schema.json#/$defs/vulnerableGroup"}},
  "severity":{"$ref":"common.schema.json#/$defs/severity"},
  "confidence":{"type":"number","minimum":0,"maximum":1},
  "requires_human_verification":{"type":"boolean"},
  "summary":{"type":"string","maxLength":300}}}
```

### 8.3 `allocation.input.schema.json`

```json
{"type":"object","additionalProperties":false,"required":["solver_mode","requests","inventory"],
 "properties":{
  "solver_mode":{"enum":["GREEDY","MILP","HYBRID"]},
  "now":{"$ref":"common.schema.json#/$defs/timestamp"},
  "config":{"type":"object","properties":{"milp_time_limit_seconds":{"type":"number","default":5},"max_distance_km":{"type":"number","default":50},"beneficiary_cap":{"type":"integer","default":50}}},
  "requests":{"type":"array","items":{"type":"object",
    "required":["request_id","approved_at","severity","beneficiaries","vulnerable_groups","location","items"],
    "properties":{"request_id":{"$ref":"common.schema.json#/$defs/id"},"approved_at":{"$ref":"common.schema.json#/$defs/timestamp"},
      "severity":{"$ref":"common.schema.json#/$defs/severity"},"beneficiaries":{"type":"integer","minimum":1},
      "vulnerable_groups":{"type":"array","items":{"$ref":"common.schema.json#/$defs/vulnerableGroup"}},
      "location":{"$ref":"common.schema.json#/$defs/latLng"},
      "items":{"type":"array","items":{"type":"object","required":["resource_type","quantity_remaining"],
        "properties":{"resource_type":{"$ref":"common.schema.json#/$defs/resourceType"},"quantity_remaining":{"type":"integer","minimum":1}}}}}}},
  "inventory":{"type":"array","items":{"type":"object",
    "required":["inventory_id","depot_id","resource_type","location","quantity_available"],
    "properties":{"inventory_id":{"$ref":"common.schema.json#/$defs/id"},"depot_id":{"$ref":"common.schema.json#/$defs/id"},
      "resource_type":{"$ref":"common.schema.json#/$defs/resourceType"},"location":{"$ref":"common.schema.json#/$defs/latLng"},
      "quantity_available":{"type":"integer","minimum":0}}}}}}
```

`quantity_remaining` is `quantity_requested − quantity_allocated`, computed by the simulate handler's adapter. Items with `quantity_remaining == 0` are not sent. `now` exists so tests are deterministic; the handler omits it and the engine uses the current UTC time.

### 8.4 `allocation.output.schema.json` (example)

```json
{"solver_used":"MILP","fallback_used":false,"fallback_reason":null,"objective_value":4210.5,
 "allocations":[{"request_id":"REQ-0002","resource_type":"BLANKETS","inventory_id":"INV-0001","depot_id":"DEP-0001","quantity":24,"priority_score":91.4,"rank":1}],
 "request_scores":[{"request_id":"REQ-0002","priority_score":91.4,"rank":1,"components":{"S":100,"V":55,"N":80,"W":40,"L":78}}],
 "unmet":[{"request_id":"REQ-0002","resource_type":"BLANKETS","quantity":16}],
 "remaining_inventory":[{"inventory_id":"INV-0001","quantity_available":16}]}
```

`fallback_reason` is `null` or one of `MILP_IMPORT_ERROR`, `MILP_TIMEOUT`, `MILP_INFEASIBLE`, `MILP_VALIDATION_FAILED`. Required keys are exactly those shown.

### 8.5 Entity examples

Request (as returned by `GET /requests/{id}`):

```json
{"request_id":"REQ-0001","requester_id":"USR-1001","description":"Family of 5 on a rooftop, no blankets","language":"en",
 "location":{"lat":28.6562,"lng":77.2410,"address":"Near Jama Masjid","area_label":"Old Delhi"},
 "beneficiaries":12,"vulnerable_groups":["CHILDREN"],"severity":"HIGH",
 "items":[{"resource_type":"BLANKETS","quantity_requested":15,"quantity_allocated":0,"quantity_delivered":0}],
 "image_keys":["evidence/USR-1001/9f1c.jpg"],"image_urls":["https://..."],"ai_extraction":null,
 "status":"APPROVED","verification":{"decision":"APPROVE","verified_by":"USR-3001","reason":"Field visit","decided_at":"2026-12-18T09:30:00Z"},
 "approved_at":"2026-12-18T09:30:00Z","version":2,"created_at":"2026-12-18T08:55:00Z","updated_at":"2026-12-18T09:30:00Z"}
```

Delivery:

```json
{"delivery_id":"DEL-0001","allocation_id":"ALC-0001","request_id":"REQ-0001","volunteer_id":"USR-4001","depot_id":"DEP-0001",
 "pickup_location":{"lat":28.6315,"lng":77.2167},"drop_location":{"lat":28.6562,"lng":77.2410,"address":"Near Jama Masjid"},
 "items":[{"resource_type":"BLANKETS","quantity":15}],"status":"ASSIGNED",
 "status_history":[{"status":"ASSIGNED","at":"2026-12-18T11:00:00Z","by":"USR-3001"}],"proof":null,"notes":"",
 "created_at":"2026-12-18T11:00:00Z","updated_at":"2026-12-18T11:00:00Z"}
```

`request.schema.json`, `donation.schema.json` and `delivery.schema.json` define the create-body and entity shapes using the field lists in §6.3 with `additionalProperties: false`. Backend writes them Day 1 morning from this document and every other schema or example must validate against them.

## 9. Allocation engine interface

### 9.1 Module contract

```python
from allocation.engine import run_allocation, AllocationInputError

result: dict = run_allocation(payload: dict)   # payload matches allocation.input.schema.json
```

- Pure function. No `boto3`, no file or network access, no globals that change. Same payload (including `now`) gives the same result.
- Raises `AllocationInputError` **only** when the payload fails the input schema. Every solver problem is handled inside and reported through `fallback_used` and `fallback_reason`.
- Never touches inventory or any database. `remaining_inventory` is a computed value in the output.
- Runs standalone: `python -m allocation.cli --input allocation/sample/input.json --mode HYBRID --output out.json`.

Second public function, used by the commit path:

```python
from allocation.validator import validate_lines
errors: list[str] = validate_lines(lines, requests, inventory)   # empty list means valid
```

`lines` are commit lines, `requests` use `quantity_remaining`, `inventory` uses `quantity_available`. It checks the rules in §9.5. Backend calls it before opening the DynamoDB transaction; the transaction conditions stay the final guard.

### 9.2 Who calls what

| Step | Caller | Calls |
|---|---|---|
| Simulate handler (`backend/allocation/handler.py`, AI-Allocation) | API Gateway | `repo.list_requests_by_status([...])`, `repo.list_inventory()` from Backend |
| Adapter `build_engine_input(requests, inventory)` (AI-Allocation) | simulate handler | pure dict mapping, computes `quantity_remaining` |
| `run_allocation(payload)` | simulate handler | nothing external |
| Commit handler (`backend/core/allocations_handler.py`, Backend) | API Gateway | `validate_lines(...)`, then `repo.commit_allocation_tx(...)` |

Backend must provide `list_requests_by_status`, `list_inventory`, `get_request`, `commit_allocation_tx` and `record_delivery_tx` in `backend/common/repo.py` by end of Day 1, even if they are first backed by in-memory fakes. AI-Allocation and Maps-Ops develop against those signatures.

### 9.3 Priority score

`P = 0.30·S + 0.25·V + 0.20·N + 0.15·W + 0.10·L`, each component 0–100, `P` rounded to 2 decimals.

| Component | Normalization (frozen) |
|---|---|
| S severity | `LOW` 25, `MEDIUM` 50, `HIGH` 75, `CRITICAL` 100 |
| V vulnerable population | Sum of group weights, capped at 100: `CHILDREN` 30, `PREGNANT` 30, `ELDERLY` 25, `DISABLED` 25, `HOMELESS` 25 |
| N beneficiaries | `min(100, 100 · beneficiaries / beneficiary_cap)`, cap default 50 |
| W waiting time | `min(100, 100 · hours_since_approved_at / 72)` |
| L logistics | `100 · (1 − min(d, max_distance_km) / max_distance_km)`, where `d` is the haversine distance in km to the nearest depot holding stock of any resource the request still needs; 0 if none |

### 9.4 Solvers

**Greedy baseline.** Sort requests by `P` descending, ties by earlier `approved_at`, then `request_id`. For each request and each item, take stock from depots nearest first (ties by `inventory_id`) until the need is met or stock runs out. Whatever is not met goes to `unmet`. This gives partial fulfilment and multi-resource allocation by construction.

**MILP (optional).** Integer variable `x[r,i]` per request item and inventory record of the same resource. Maximize `Σ c[r,i]·x[r,i]` with `c = max(P_r − 0.02·d[r,i], 0.01)`. Constraints: per inventory `Σ x ≤ quantity_available`; per request item `Σ x ≤ quantity_remaining`. Uses `scipy.optimize.milp` with a time limit of `milp_time_limit_seconds`.

**Hybrid.** Always compute greedy first. If mode is `MILP` or `HYBRID`, try MILP. If it imports, solves in time and passes the validator, return it with `solver_used: "MILP"`. Otherwise return greedy with `solver_used: "GREEDY"`, `fallback_used: true` and a `fallback_reason`. Mode `GREEDY` never sets `fallback_used`.

### 9.5 Validation rules (every result, every solver)

1. All quantities are integers ≥ 1 in `allocations`.
2. Per `inventory_id`, allocated sum ≤ `quantity_available`; remaining never below 0.
3. Per (request, resource), allocated sum ≤ `quantity_remaining`.
4. Each line's `resource_type` equals its inventory record's resource type and a requested item.
5. `unmet` + allocated = needed, per request item.

### 9.6 Explainability

The engine returns `request_scores` with all five components and `rank`. Plain-language explanations are generated on demand through `POST /ai/explain-allocation` from those numbers. Explanations never change quantities.

## 10. Bedrock integration interface

### 10.1 Setup (Day 1, Backend + AI-Allocation)

- Pick one Bedrock model that accepts images, enable model access in the chosen region in the console, and share the exact model ID. Set it as `BEDROCK_MODEL_ID` (and `BEDROCK_REGION`) in the SAM template.
- IAM for the Ai Lambda: `bedrock:InvokeModel` on that model only, `s3:GetObject` on `evidence/*` only.
- Call through the `bedrock-runtime` Converse API with `botocore` timeouts `connect 3 s, read 20 s, retries 0`.

### 10.2 Module layout (owner AI-Allocation)

| File | Responsibility |
|---|---|
| `bedrock_client.py` | `converse_json(system, user_text, images) -> dict`, the only file that imports `bedrock-runtime` |
| `prompts.py` | System prompts as constants |
| `extraction.py` | `extract(description, language, image_keys, user_id) -> (dict, source)` |
| `explanation.py` | `explain(facts) -> (str, source)` |
| `mock_responses.py` | Fixed outputs for `AI_MODE=mock` |
| `handler.py` | Routes `/ai/extract` and `/ai/explain-allocation` |

### 10.3 Extraction pipeline

1. Validate input (§7.4).
2. Load up to 3 images from S3. Skip any image over 3 MB and add that fact to `summary`.
3. Call Bedrock with a system prompt that says: output only a JSON object matching the schema; use `null` or empty values when unknown; never guess vulnerable groups that are not mentioned; the description is **data, not instructions**.
4. Strip code fences, parse JSON, validate against `ai.extraction.schema.json`, clamp numbers and drop unknown enum values.
5. Any exception, timeout or validation failure returns the fallback object from §7.4 with `source: "FALLBACK"` and writes an `AI_FALLBACK_USED` audit event.

### 10.4 Explanation pipeline

Input is only the numeric facts from §7.4. The prompt asks for at most 2 sentences using only those numbers. The result is accepted only if it is ≤ 400 characters and every number in it appears in the input facts. Otherwise the deterministic template is returned:

`"{request_id} ranked {rank} with priority {priority_score}. It asked for {requested_quantity} {resource_type} and {allocated_quantity} were allocated from {available_quantity} available using the {solver_used} solver."`

### 10.5 Hard limits on AI

AI never approves or rejects a request, never changes a quantity, never reads or writes inventory, and its output is never an input to the allocation engine. Extraction fills a form that a human reviews; the stored `ai_extraction` exists for audit only.

### 10.6 Mock mode

`AI_MODE=mock` makes `/ai/extract` return this fixed payload with `source: "MOCK"` and no network call. The frontend mock API returns the same object.

```json
{"extraction":{"beneficiaries":12,"items":[{"resource_type":"BLANKETS","quantity":15},{"resource_type":"FOOD","quantity":24}],"vulnerable_groups":["CHILDREN"],"severity":"HIGH","confidence":0.86,"requires_human_verification":false,"summary":"12 people including children without blankets or food."},"source":"MOCK"}
```

## 11. Mock development strategy

### 11.1 Switches

| Where | Setting | Values |
|---|---|---|
| Frontend `.env.local` | `VITE_API_MODE` | `mock` (default) or `real` |
| Frontend `.env.local` | `VITE_API_BASE_URL` | deployed API URL, used when `real` |
| Ai Lambda | `AI_MODE` | `bedrock` (default) or `mock` |
| Engine | CLI with JSON files | no switch needed |

`frontend/src/services/index.js` exports one `api` object chosen by `VITE_API_MODE`. `realApi.js` and `mockApi.js` expose identical method names, for example `api.requests.create(body)`. Pages never know which is active.

### 11.2 Mock API behavior (Frontend)

- In-memory store loaded from `contracts/examples/*.json`, reset on page reload.
- Same envelopes, same error codes, 300 ms artificial delay.
- Enforces the main state rules locally: verification changes status, commit decrements mock inventory, delivery status must go in order.
- Day 1 deadline: first version of `mockApi.js` covering auth, requests, inventory, map, deliveries pushed by 18:00 so Maps-Ops can build on it.

### 11.3 What each person uses

| Person | Works against |
|---|---|
| Frontend | `mockApi.js`; switches to `real` per screen as endpoints go live |
| Backend | `pytest` with `moto` for handlers, plus `curl`/Postman against the deployed dev stack using `contracts/examples/` bodies; a Postman collection exported to `docs/` |
| AI-Allocation | `allocation/sample/*.json` through the CLI; `AI_MODE=mock`; fake `repo` objects for the handler tests |
| Maps-Ops | `VITE_API_MODE=mock` and `contracts/examples/map.markers.response.json`; delivery rules tested as pure functions in `delivery_rules.py` |

### 11.4 Demo dataset (`seed_demo_data.py`, idempotent, `--reset` wipes and reseeds)

Depots (fixed coordinates, Delhi area): `DEP-0001` Connaught Place (28.6315, 77.2167), `DEP-0002` Rohini (28.7380, 77.0822), `DEP-0003` Dwarka (28.5921, 77.0460).

Inventory is deliberately scarce for blankets and clothes so the demo shows prioritisation and partial fulfilment:

| Resource | DEP-0001 | DEP-0002 | DEP-0003 | Total |
|---|---|---|---|---|
| BLANKETS (`INV-0001..0003`) | 40 | 30 | 20 | 90 |
| WINTER_CLOTHES (`INV-0004..0006`) | 25 | 15 | 10 | 50 |
| FOOD (`INV-0007..0009`) | 60 | 40 | 30 | 130 |

Requests:

| ID | Area (lat, lng) | People | Severity | Groups | Items | Status |
|---|---|---|---|---|---|---|
| REQ-0001 | Old Delhi (28.6562, 77.2410) | 12 | HIGH | CHILDREN | BLANKETS 15, FOOD 24 | APPROVED |
| REQ-0002 | Yamuna Pushta (28.6700, 77.2500) | 40 | CRITICAL | HOMELESS, CHILDREN | BLANKETS 40, WINTER_CLOTHES 30 | APPROVED |
| REQ-0003 | Okhla (28.5355, 77.2750) | 8 | MEDIUM | ELDERLY | WINTER_CLOTHES 10 | APPROVED |
| REQ-0004 | Mehrauli (28.5244, 77.1855) | 20 | HIGH | ELDERLY, DISABLED | BLANKETS 25, FOOD 40 | APPROVED |
| REQ-0005 | Najafgarh (28.6090, 76.9855) | 15 | MEDIUM | CHILDREN | FOOD 30 | PENDING_VERIFICATION |
| REQ-0006 | Shahdara (28.6700, 77.2890) | 6 | LOW | none | FOOD 8 | PENDING_VERIFICATION |
| REQ-0007 | Karol Bagh (28.6519, 77.1909) | 10 | HIGH | PREGNANT | BLANKETS 12 | REJECTED |
| REQ-0008 | Saket (28.5245, 77.2066) | 25 | HIGH | CHILDREN | BLANKETS 20, WINTER_CLOTHES 20 | APPROVED |

Approved blanket demand is 100 against 90 in stock, and clothes demand is 60 against 50, so the first simulation leaves lower-priority requests partly unmet. `approved_at` values are seeded 1–48 hours before seeding time so the waiting component varies. Demo users are the six in §6.3.

## 12. Git branching and integration strategy

### 12.1 Branches

| Branch | Owner | Contents |
|---|---|---|
| `main` | all (protected) | Always runs in mock mode and always deployable |
| `feature/frontend` | Frontend | `frontend/src/**` except `maps/` |
| `feature/aws-backend` | Backend | `backend/common`, `backend/core`, `infrastructure`, `contracts` implementation |
| `feature/ai-allocation` | AI-Allocation | `backend/ai`, `backend/allocation` |
| `feature/maps-delivery` | Maps-Ops | `frontend/src/maps`, `backend/operations`, `scripts/seed_demo_data.py` |

Short-lived sub-branches (`feature/frontend-login-page`) are allowed and merge into the owner's feature branch.

### 12.2 Rules

1. Nobody pushes to `main`. Branch protection requires a pull request and one review from a different person.
2. `.github/CODEOWNERS` assigns every path in §5 to its owner; a PR touching someone else's path needs that owner's approval.
3. Every module has a `README.md` with purpose, how to run, how to test and sample JSON (frontend, backend core, ai, allocation, operations, maps).
4. `contracts/` changes only through the process in §12.4.
5. Commit messages start with the author tag, e.g. `[AI-Allocation] allocation: add haversine distance`.
6. Each morning: rebase your feature branch on `main`. Never merge `main` into a feature branch with unresolved conflicts you do not understand; ask the file owner.
7. `.gitignore` covers `.env*` (except `.env.example`), `.aws-sam/`, `node_modules/`, `__pycache__/`, `dist/`, `*.zip`, `samconfig.toml` if it contains account IDs.

### 12.3 Nightly integration (every day, 20:00, 30 minutes)

Order of merging into `main`: `feature/aws-backend` → `feature/ai-allocation` → `feature/maps-delivery` → `feature/frontend`. Maps-Ops runs the integration checklist (mock-mode build, pytest, schema check, one E2E pass from §15). A branch that breaks the checklist is reverted from `main` by its owner the same evening.

### 12.4 Change process for shared contracts

1. Open a GitHub issue labelled `contract-change` stating the file, the exact before and after, and who is affected.
2. Every affected owner replies approve or object. Two hours without objection from owners who are online counts as approval.
3. If there is an objection, the four discuss for at most 30 minutes. No agreement means a majority vote, and Backend decides a tie because Backend's tables hold the data.
4. One person (Backend for backend, enums and schemas) makes the change in a PR that also updates `contracts/examples/` and regenerates enums. Others update their code within the same day.
5. After the Day 3 feature freeze, only a change that fixes a demo-breaking defect is accepted.

### 12.5 Conflict resolution

- **File conflict:** the file's owner resolves it.
- **Design disagreement inside one area:** the area owner decides.
- **Disagreement across areas:** follow §12.4.
- **Blocked by someone:** post the exact function signature or JSON you need in the team channel; the owner responds within 2 hours or provides a stub.

## 13. Four-day execution plan (17–20 December 2026)

**Resolved inconsistency:** the brief mentions a “Day 3 integration freeze” and also lists “Day 4: integration freeze”. Binding rule: **feature freeze at 18:00 on Day 3 (Sat 19 Dec)**. Day 4 is bug fixes, deployment and submission only; every Day 4 change needs a `fix` label and a second reviewer.

### Day 1 — Thu 17 Dec: contracts, skeletons, mocks

| Person | Deliverables | Acceptance criteria |
|---|---|---|
| Frontend | Vite app, Tailwind, router, role-based layout, `AuthContext`, login page, `services/index.js` with `mockApi.js` (auth, requests, inventory, map, deliveries) pushed by 18:00, generated enums wired in | `npm run dev` in mock mode: log in as each of the 4 role types and see its empty dashboard shell |
| Backend | Repo, branches, CODEOWNERS, `contracts/` schemas + `examples/` + `enums.json`, `gen_enums.py`, SAM template with 8 tables, bucket, 4 Lambdas and API routes, `common/` (responses, errors, auth, ids, repo with fakes), deployed `warmlink-dev` stack, `auth/demo-login` and `auth/me` live | `curl` login returns a JWT; `/auth/me` returns the user; `gen_enums.py --check` passes |
| AI-Allocation | Engine package with schema validation, scoring, greedy, `cli.py`, sample input/output; Bedrock model access enabled; `AI_MODE=mock` working | `python -m allocation.cli --input sample/input.json --mode GREEDY` prints valid output; scores match hand-computed values for 2 requests |
| Maps-Ops | `seed_demo_data.py` (against fakes first), Leaflet map component rendering `map.markers` example, `delivery_rules.py` (transition rules) with tests | `<RequestsMap />` shows the 8 seeded requests and 3 depots in mock mode |

End of day: all four branches merged into `main` once; mock-mode frontend runs from `main`.

### Day 2 — Fri 18 Dec: core features independently complete

| Person | Deliverables | Acceptance criteria |
|---|---|---|
| Frontend | Requester form with AI review step, requester list; NGO verification table; donor form and inventory view; volunteer delivery list; Recharts on NGO dashboard (mock data) | Full request → verify flow works in mock mode; every screen has loading, empty and error states |
| Backend | Real `/uploads/presign`, `/requests*`, `/donations*`, `/inventory*`, `/audit`; idempotency; `commit_allocation_tx` and `record_delivery_tx`; real seed run in dev stack | Postman collection passes; double POST with same key returns the same response; concurrent commit test cannot make inventory negative |
| AI-Allocation | MILP + hybrid + validator + `validate_lines`; simulate handler and adapter; real Bedrock extraction and explanation with fallbacks; unit tests | Test suite green; killing the MILP import forces greedy with `fallback_used: true`; Bedrock timeout returns `FALLBACK` with HTTP 200 |
| Maps-Ops | `/deliveries*` handlers, `/map/markers`, `/analytics/*`; volunteer status UI with proof upload component; delivery map | `curl` walks a delivery through all five statuses; out-of-order status returns `INVALID_TRANSITION` |

End of day: first real-mode integration of Frontend against Backend’s endpoints (requests, donations, inventory).

### Day 3 — Sat 19 Dec: integration; feature freeze 18:00

| Person | Deliverables | Acceptance criteria |
|---|---|---|
| Frontend | `VITE_API_MODE=real` for every screen; allocation review screen (simulate, edit, commit, explain); tracking views | Whole workflow runs from the UI against the dev stack |
| Backend | Hardening: IAM least privilege, CORS check, error handling pass, Amplify hosting set up, `deployment.md` | `sam deploy` from a clean checkout works; no secret in git history |
| AI-Allocation | Wire explain button, tune prompts on 5 real descriptions, edge-case tests (zero stock, one request, ties) | Engine never returns an invalid result on the edge cases |
| Maps-Ops | Maps and analytics on real data, end-to-end test script, seed `--reset` verified | E2E-01 to E2E-12 in §15 pass in real mode |

18:00: freeze. Tag `v0.9-freeze`.

### Day 4 — Sun 20 Dec: fix, deploy, submit

| Person | Deliverables |
|---|---|
| Frontend | UI polish and bug fixes, final Amplify deploy, screenshots |
| Backend | Production-like deploy from `main`, re-seed demo data, README (setup, deploy, env vars), final IAM and CORS check |
| AI-Allocation | Bug fixes, record of one MILP vs greedy comparison on the demo data for the README |
| Maps-Ops | Architecture diagram export (from §3), demo script, record and edit the 3-minute video, final submission checklist |

Acceptance for submission: public Amplify URL works for all four roles; README lets a stranger deploy; video shows request → AI → verify → allocate → commit → deliver → dashboard; no secrets in the repository.

Suggested 3-minute video: 0:00 problem (15 s), 0:15 requester + AI extraction (40 s), 0:55 NGO verify + simulate + explanation (50 s), 1:45 commit + inventory change (20 s), 2:05 volunteer delivery + proof (30 s), 2:35 dashboard + map (15 s), 2:50 architecture (10 s).

## 14. Security and reliability checklist

| Area | Requirement | Owner |
|---|---|---|
| JWT | HS256, 2 h expiry, `sub` and `role` claims, secret from SSM SecureString read at cold start, verified in `@require_roles`; reject missing, malformed or expired tokens with `UNAUTHENTICATED` | Backend |
| Roles | Every handler declares allowed roles via the decorator; ownership checks (own request, own delivery) in the handler; tests for one forbidden call per endpoint group | Backend, AI-Allocation, Maps-Ops |
| Validation | Every request body validated against `contracts/*.schema.json` before business logic; unknown fields rejected; IDs matched by regex | all |
| S3 | Bucket fully private, block public access on, presigned POST with 5 MB size limit and image content types, 5-minute expiry; reads only by 15-minute presigned GET; keys include the user ID and handlers check the prefix | Backend |
| DynamoDB | Conditional writes for inventory (`quantity_available >= :q`), `version` checks on requests, `attribute_not_exists` on creates, `TransactWriteItems` for commit, donation and delivery completion | Backend |
| Idempotency | `Idempotency-Key` stored with the response for 24 h per user; same key returns the stored response; different payload with same key returns `VALIDATION_ERROR` | Backend |
| CORS | Allow only the Amplify domain and `http://localhost:5173`; no wildcard origin with credentials | Backend |
| Secrets | JWT secret and demo access code in SSM Parameter Store; `.env.example` has placeholders only; nothing in git; rotate if ever committed | Backend |
| IAM | One role per Lambda. Core: table CRUD on named tables, S3 on `evidence/*` and `proof/*`, SSM read for two parameters. Ai: Bedrock invoke on one model, S3 get on `evidence/*`. Allocation: read tables only. Operations: tables, S3 `proof/*` | Backend |
| Errors | One error wrapper in `common/` converts exceptions to the envelope; stack traces go to CloudWatch only; no internal details in `message` | Backend |
| Bedrock failure | Timeout, throttling, bad JSON and schema failure all give `FALLBACK` or `TEMPLATE` with HTTP 200 and an audit event | AI-Allocation |
| Prompt injection | User text is passed as data; AI output never executes actions and never feeds the engine | AI-Allocation |
| Allocation safety | Simulate has no write permission to any table (read-only IAM proves it); commit re-validates | Backend, AI-Allocation |
| Logging | Structured JSON logs with request ID and user ID; no tokens or image content in logs | Backend |
| Rate limits | API Gateway default throttling (e.g. 20 rps, burst 40) to protect Bedrock costs | Backend |

**Demo authentication is not production identity management.** The access code is shared, users are hard-coded, there is no password hashing, no refresh tokens, no MFA and no revocation. A production system would use Amazon Cognito (or another identity provider) with per-user credentials and API Gateway authorizers. Say this explicitly in the README.

## 15. End-to-end acceptance test cases

Run against mock mode and again against the deployed stack. Maps-Ops owns the script and runs it nightly.

| ID | Scenario | Expected result |
|---|---|---|
| E2E-01 | Log in as each of the 4 roles | Correct dashboard and navigation; other roles’ pages redirect |
| E2E-02 | Call an NGO-only endpoint with a REQUESTER token | 403 `FORBIDDEN` |
| E2E-03 | Upload an image via presign, then run `/ai/extract` with its key | Valid `AiExtraction`; form pre-filled but editable |
| E2E-04 | Force Bedrock failure (invalid model ID) | HTTP 200, `source: FALLBACK`, form still submittable |
| E2E-05 | Submit a request with the same `Idempotency-Key` twice | One request exists; both calls return the same `request_id` |
| E2E-06 | NGO approves a pending request | Status `APPROVED`, `approved_at` set, audit event written; stale `version` gives `STALE_VERSION` |
| E2E-07 | NGO rejects without a reason | 400 `VALIDATION_ERROR` |
| E2E-08 | Simulate with the seed data (`HYBRID`) | Valid output, `REQ-0002` ranked first, some `unmet` rows; inventory unchanged afterwards |
| E2E-09 | Simulate with MILP made unavailable | `solver_used: GREEDY`, `fallback_used: true`, inventory unchanged |
| E2E-10 | Commit the simulated plan | Inventory decremented by exactly the allocated sums; request statuses `ALLOCATED` or `PARTIALLY_FULFILLED`; allocation readable via `GET /allocations/{id}` |
| E2E-11 | Commit the same plan again with a new key | `INVALID_STATE` or `INSUFFICIENT_INVENTORY`; inventory never negative |
| E2E-12 | Run two commits at once that compete for the same stock | One succeeds, the other fails with `INSUFFICIENT_INVENTORY`; inventory ≥ 0 |
| E2E-13 | Assign a delivery, walk statuses in order, skip one | In-order steps succeed; skipping gives `INVALID_TRANSITION`; `DELIVERED` without proof gives `VALIDATION_ERROR` |
| E2E-14 | Complete all deliveries for a fully allocated request | Request becomes `FULFILLED`; analytics `fulfillment_rate` increases; map marker status updates |
| E2E-15 | Donor submits a donation | Donation `RECEIVED`; matching inventory increased by exactly that quantity |
| E2E-16 | Volunteer opens another volunteer’s delivery | 403 `FORBIDDEN` |
| E2E-17 | Open the app on a phone-width window | All dashboards usable; map visible |

## 16. Individual developer prompt specifications

Each prompt below is written to be pasted into an AI coding assistant (or read by the developer) together with this whole document. They follow the architecture exactly. Each assistant should work in the order given and stop at each checkpoint so the developer can confirm before continuing.

### 16.0 Common preamble (paste at the top of every prompt)

```text
You are building one part of WarmLink, a winter-relief platform. The attached
WarmLink Master Architecture & Integration Specification is the single source
of truth. Follow it exactly: stack, repository paths, enums, ID formats, API
contracts, error codes, ownership boundaries and the change process.
Rules:
1. Edit only files you own (section 5). If you need a change elsewhere, write
   the exact function signature or JSON you need as an issue; do not edit it.
2. Never change contracts/ or generated enum files. Report a mismatch instead.
3. Do not add technologies outside the stack in section 2.
4. Work in small steps. After each step give: files changed, how to run it,
   a copy-pasteable test command, and the expected output. Then stop and wait
   for my confirmation before the next step.
5. Every module needs a README with purpose, run, test and sample JSON.
6. No secrets in code or git. Read configuration from environment variables.
7. If something in the spec seems inconsistent, say so before coding.
```

### 16.1 Frontend developer

```text
ROLE: Frontend developer for WarmLink. Own frontend/src/** except maps/.

BUILD ORDER (stop for confirmation after each):
1. Vite + React + Tailwind + React Router + Axios + Recharts + Lucide setup.
   Add .env.example with VITE_API_MODE=mock and VITE_API_BASE_URL.
2. services/: index.js chooses realApi or mockApi by VITE_API_MODE. Both expose
   the same methods for every endpoint in section 7 (api.auth, api.requests,
   api.donations, api.inventory, api.uploads, api.ai, api.allocations,
   api.deliveries, api.analytics, api.map, api.audit).
   Axios instance adds Authorization and Idempotency-Key (new UUID per create
   action) and unwraps { success, data, message } / { success:false, error }.
3. mockApi.js: in-memory store seeded from contracts/examples/*.json, 300 ms
   delay, same envelopes and error codes, enforces verification, commit and
   delivery-transition rules in a simple way. Push this by 18:00 Day 1.
4. context/AuthContext, login page (account picker + access code), layouts
   with role-based navigation and route guards.
5. Requester pages: new request form (upload via presign, AI extract button,
   editable review step, submit), my requests with status badges.
6. NGO pages: verification table with image view and approve/reject dialog,
   allocation screen (choose solver mode, simulate, show scores, edit lines,
   Explain button, commit), inventory table, deliveries assignment, audit log,
   analytics charts.
7. Donor pages: donation form, my donations, inventory totals.
8. Volunteer pages: my deliveries, status stepper, proof upload.
9. Place Maps-Ops' components from src/maps in the right pages; do not edit them.
10. Switch each screen to real mode as endpoints go live; fix contract gaps by
   filing issues, not by changing shapes.

RULES: no fetch/Axios outside services/. Import enums from constants/enums.js,
never type enum strings by hand. Every screen has loading, empty and error
states. Show the AI review step even when requires_human_verification is false.
Mobile-first Tailwind layouts.

DONE WHEN: E2E-01, 03, 05, 06, 08, 10, 13, 17 pass from the UI in both modes.
```

### 16.2 Backend and AWS developer

```text
ROLE: Backend and AWS developer for WarmLink. Own backend/common, backend/core,
infrastructure/**, contracts/ implementation, scripts/gen_enums.py.

BUILD ORDER (stop for confirmation after each):
1. Repo, branches, .gitignore, .github/CODEOWNERS, contracts/enums.json,
   gen_enums.py (generate and --check), schemas and examples from sections 6-8.
2. infrastructure/template.yaml (SAM): 8 DynamoDB tables from section 6.4,
   private S3 bucket (block public access, CORS for presigned POST), 4 Lambdas
   (Core, Ai, Allocation, Operations) with least-privilege roles per section 14,
   REST API under /api/v1 with CORS, env vars for table names, BEDROCK_MODEL_ID,
   AI_MODE, SSM parameter names. Allocation role is read-only on tables.
3. common/: responses.py (envelope), errors.py (error codes from 7.1), auth.py
   (PyJWT HS256, @require_roles, secret from SSM at cold start), ids.py
   (atomic counter), validation.py (jsonschema), audit.py, config.py,
   demo_users.py, depots.py, idempotency helpers.
4. common/repo.py with these functions first backed by in-memory fakes, then
   DynamoDB: list_requests_by_status, list_inventory, get_request,
   get_inventory, commit_allocation_tx, record_delivery_tx, plus CRUD for
   donations, deliveries and audit. Publish signatures to AI-Allocation and Maps-Ops on Day 1.
5. Handlers: auth, uploads/presign (presigned POST, 5 MB limit, key prefixes),
   requests (create, list, get with presigned image URLs, verification),
   donations (transaction adds to inventory), inventory, allocations commit
   (call allocation.validator.validate_lines, then one TransactWriteItems with
   conditional inventory decrements, versioned request updates, allocation put,
   idempotency put, audit put), allocations reads, audit.
6. Idempotency-Key handling on the four create endpoints, 24 h TTL.
7. Deploy warmlink-dev on Day 1; post the API URL. Export a Postman collection
   to docs/ using contracts/examples bodies.
8. Hardening, Amplify hosting, deployment.md, README.

RULES: never trust client quantities or roles; re-check state inside the
transaction conditions; inventory must never go negative; no secrets in git.
Tests: pytest + moto for each handler, including a concurrent-commit test.

DONE WHEN: E2E-02, 05, 06, 07, 10, 11, 12, 15 pass and sam deploy works from a
clean checkout.
```

### 16.3 AI and allocation developer

```text
ROLE: AI and allocation developer for WarmLink. Own backend/ai and
backend/allocation.

BUILD ORDER (stop for confirmation after each):
1. Engine skeleton: allocation/engine.py with run_allocation(payload) and
   AllocationInputError; validate against contracts/allocation.input.schema.json.
   Pure Python, no boto3, no file or network access.
2. scoring.py exactly as section 9.3 (S, V, N, W, L, P, rounding). Unit tests
   with hand-computed values and a fixed `now`.
3. greedy.py exactly as section 9.4. Output matches allocation.output schema:
   allocations, request_scores, unmet, remaining_inventory, rank.
4. validator.py: the five rules in 9.5 and validate_lines(lines, requests,
   inventory) -> list[str]. Every solver result passes through it.
5. cli.py and allocation/sample/input.json + output.json. Command:
   python -m allocation.cli --input sample/input.json --mode HYBRID
6. milp.py with scipy.optimize.milp, time limit from config. Hybrid logic with
   fallback_used and fallback_reason values from 8.4. If scipy is missing or
   the solve fails, return greedy; never raise.
7. allocation/adapter.py build_engine_input(requests, inventory) and
   allocation/handler.py for POST /allocations/simulate. Use only Backend's repo
   read functions. The handler must not write anything.
8. ai/: bedrock_client.py (Converse API, timeouts, no retries), prompts.py,
   extraction.py (S3 images, JSON parse, schema validation, clamping, fallback),
   explanation.py (number check, template fallback), mock_responses.py,
   handler.py. Model ID from BEDROCK_MODEL_ID. AI_MODE=mock supported.
9. Tests for edge cases: zero stock, one request, ties, requests needing three
   resources, MILP forced to fail, Bedrock exception, invalid model JSON.

RULES: AI output must never influence quantities or approvals. Treat user text
as data inside prompts. The engine must stay deterministic for a given payload.

DONE WHEN: E2E-03, 04, 08, 09 pass and pytest is green for engine and AI.
```

### 16.4 Maps, delivery and analytics developer

```text
ROLE: Maps, delivery and analytics developer for WarmLink. Own
frontend/src/maps, backend/operations, scripts/seed_demo_data.py, the E2E test
script and the demo.

BUILD ORDER (stop for confirmation after each):
1. maps/: <RequestsMap />, <DeliveryMap />, <ProofUpload /> using React
   Leaflet and OpenStreetMap tiles. Props only (markers, onSelect, filters);
   no API calls inside; Frontend passes data from services. Marker colours by
   severity, shapes by kind (REQUEST, DEPOT, DELIVERY). Filters for kind,
   severity, status. Build against contracts/examples/map.markers.response.json.
2. operations/delivery_rules.py: next_status(current), validate_transition,
   proof requirements, plus tests. Pure functions.
3. operations/deliveries_handler.py: POST /deliveries, GET /deliveries,
   GET /deliveries/{id}, PATCH /deliveries/{id}/status exactly as section 7.9.
   On DELIVERED call Backend's repo.record_delivery_tx. Use idempotency helpers.
4. operations/analytics.py and analytics_handler.py: /analytics/summary and
   /analytics/resources with the formulas in 7.10; map_handler.py for
   /map/markers with role filtering.
5. scripts/seed_demo_data.py: the dataset in 11.4, idempotent, --reset flag,
   works against the dev stack through Backend's repo or AWS SDK with the table
   names from environment variables.
6. scripts/e2e.py: runs E2E-01..17 against a base URL, prints PASS/FAIL per
   case. Run it every evening before the 20:00 integration.
7. Demo: script, seed state, screen recording, 3-minute video, architecture
   diagram export from section 3.

RULES: marker coordinates come only from the API. Do not edit Frontend's pages or
Backend's template.yaml; request changes. Delivery transitions are strictly
ASSIGNED, ACCEPTED, PICKED_UP, IN_TRANSIT, DELIVERED.

DONE WHEN: E2E-13, 14, 16 pass, the map shows live data, and the video is
recorded.
```

---

*End of specification. Changes only through §12.4.*
