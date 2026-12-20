# API (implemented so far)

The full contract is section 7 of architecture.md. Bodies: see contracts/examples/.

| Endpoint | Roles | Status |
|---|---|---|
| POST /auth/demo-login | public | ready |
| GET /auth/me | any | ready |
| POST /requests (needs Idempotency-Key) | REQUESTER | ready |
| GET /requests, GET /requests/{id} | REQUESTER (own), NGO | ready |
| PATCH /requests/{id}/verification | NGO | ready |
| POST /uploads/presign | REQUESTER, VOLUNTEER | ready |
| POST /donations (needs Idempotency-Key) | DONOR | ready |
| GET /donations | DONOR (own), NGO | ready |
| GET /inventory, GET /inventory/{id} | NGO, DONOR | ready |
| POST /allocations/commit (needs Idempotency-Key) | NGO | ready |
| GET /allocations, GET /allocations/{id} | NGO | ready |
| GET /audit | NGO | ready |
| /ai/*, /allocations/simulate, /deliveries*, /analytics/*, /map/markers | | waiting on AI-Allocation and Maps-Ops; 404 |

Upload: POST multipart/form-data to `upload_url`, all `fields` first, then `file`. The local
server returns a placeholder URL, so real uploads need the deployed stack.

## curl (local)

    API=http://localhost:8000/api/v1
    login() { curl -s -X POST $API/auth/demo-login \
      -d "{\"account_id\":\"$1\",\"access_code\":\"$DEMO_ACCESS_CODE\"}" \
      | python -c 'import sys,json;print(json.load(sys.stdin)["data"]["token"])'; }
    REQ=$(login USR-1001); NGO=$(login USR-3001)

    curl -s -X POST $API/requests -H "Authorization: Bearer $REQ" \
      -H "Idempotency-Key: $(python -c 'import uuid;print(uuid.uuid4())')" \
      -d '{"description":"Family of 5 without blankets","language":"en","location":{"lat":28.6562,"lng":77.241,"address":"Near Jama Masjid","area_label":"Old Delhi"},"beneficiaries":5,"vulnerable_groups":["CHILDREN"],"severity":"HIGH","items":[{"resource_type":"BLANKETS","quantity_requested":5}],"image_keys":[],"ai_extraction":null}'

    curl -s $API/requests -H "Authorization: Bearer $NGO"

    curl -s -X PATCH $API/requests/REQ-0001/verification -H "Authorization: Bearer $NGO" \
      -d '{"decision":"APPROVE","reason":"Field visit","version":1}'
