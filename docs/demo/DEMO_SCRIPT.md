# WarmLink 3-minute demo script

Owner: Maps-Ops. Target length 3:00 (never over 3:10). Record in one or two takes, then trim.
Story: one family asks for help, and the same data flows through to a delivered blanket.

## Before you record (see DEMO_CHECKLIST.md)
Reseed to the default state, then log in with six demo accounts in six browser profiles or tabs:
Requester USR-1001, NGO USR-3001, Volunteer USR-4001 (Donor USR-2001 for the short donation shot).

## Timeline

| Time | Screen | Say (short) | Action |
|---|---|---|---|
| 0:00 to 0:15 | Title, then architecture diagram (`docs/demo/architecture.png`) | "Winter relief runs out where need is highest. WarmLink verifies requests, allocates scarce stock fairly and tracks every delivery. React, API Gateway, four Lambdas, DynamoDB, S3 and Bedrock." | Show the diagram for about 8 seconds |
| 0:15 to 0:40 | Requester: new request | "A requester uploads a photo and describes the need in plain words. Bedrock fills the form, the requester checks and edits it." | Upload image, type description, click extract, edit one field, submit. Status shows `PENDING_VERIFICATION` |
| 0:40 to 1:00 | NGO: verification queue | "AI never approves anything. A human NGO coordinator does." | Open the new request, approve it. Mention the audit log entry |
| 1:00 to 1:40 | NGO: allocation | "Blankets: 100 requested, 90 in stock. Simulate scores every request by severity, vulnerable groups, size and waiting time. Nothing is written yet." | Run simulate. Point at rank 1 (REQ-0002, CRITICAL, 40 people) and at the unmet column. Open one explanation. Commit. "Commit takes the stock in one atomic step." |
| 1:40 to 1:55 | NGO: assign delivery | "The NGO assigns a volunteer from the committed allocation." | Create delivery for REQ-0002, volunteer USR-4001 |
| 1:55 to 2:25 | Volunteer view with `DeliveryMap` | "The volunteer sees pickup and drop on the map. Statuses go strictly one step at a time." | Accept, picked up, in transit. Try to skip (optional 3 s), then upload proof photo and mark delivered |
| 2:25 to 2:45 | NGO: map and analytics | "The same data updates the live map and the numbers." | `RequestsMap`: show colours by severity and the new FULFILLED state. Analytics: fulfilment rate up |
| 2:45 to 3:00 | Closing slide | "Idempotent writes, optimistic locking, a greedy fallback when the optimiser fails, and everything auditable. Demo login is not production identity; production would use Cognito." | End |

## Must-hit proof points
1. Human verification before allocation.
2. Scarcity: 100 requested vs 90 in stock, so someone is only partly served.
3. Strict delivery steps plus proof photo.
4. Map and analytics read the same data.

## Backup plans
- Bedrock slow or failing: the fallback extraction appears automatically. Say "AI is optional; a human fills the form". That is E2E-04.
- MILP failing: greedy result shows with a fallback notice (E2E-09). Say it is by design.
- Anything breaks mid-take: stop, reseed (about 20 seconds), retake that section only.
- Live demo not possible: reseed with `--with-deliveries` and show the volunteer, map and analytics sections from that state.
