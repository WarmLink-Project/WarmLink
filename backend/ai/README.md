# AI module

The Lambda entry point is `ai.handler.handler`. Both routes require a demo JWT in the `Authorization: Bearer <token>` header.

| Route | Roles | Request | Response data |
| --- | --- | --- | --- |
| `POST /api/v1/ai/extract` | REQUESTER, NGO | `description`, two-letter `language`, optional `image_keys` | `extraction` and `source` (`BEDROCK`, `FALLBACK`, or `MOCK` when `AI_MODE=mock`) |
| `POST /api/v1/ai/explain-allocation` | NGO | Request ID, resource, priority score, requested, allocated and available quantities, and solver | `explanation` and `source` (`BEDROCK` or `TEMPLATE`) |

Both routes use the shared API envelope. Model failures return HTTP 200 with the fallback source. Live extraction records one run or fallback event. Live explanation records one event only for a fallback. Mock mode skips AWS and audit writes.

## Extraction

Use `extract(description, language, image_keys, user_id)` from `ai.extraction`. It returns the extraction dictionary and its source. For live extraction, set `BEDROCK_MODEL_ID` and `BEDROCK_REGION`. Set `UPLOADS_BUCKET` when passing caller-owned evidence keys. Each image is limited to 3 MiB, and `AI_MAX_IMAGE_BYTES` can set a lower limit.

Live extraction retains numeric counts only when it can match them with explicit digits next to supported beneficiary or resource labels in the description. Images can provide context for extraction. Image-only counts and counts the matcher cannot confirm require human review.

Run this offline example from `backend/`. Mock mode returns the fixed architecture fixture.

```sh
AI_MODE=mock ~/Desktop/warmlink/.venv/bin/python -c 'from ai.extraction import extract; print(extract("There are 12 people including children who need blankets and food.", "en", [], "USR-1001"))'
```

Run the AI tests from `backend/`.

```sh
PYTHONDONTWRITEBYTECODE=1 ~/Desktop/warmlink/.venv/bin/python -m pytest -q -p no:cacheprovider ai/tests
```

## Allocation explanations

Pass the Section 7.4 request fields to `ai.explanation.explain(facts)`. The function returns an explanation string and its source. Live mode uses the same Bedrock configuration as extraction. Invalid model output, Bedrock failures, and `AI_MODE=mock` return a deterministic explanation with source `TEMPLATE`.
