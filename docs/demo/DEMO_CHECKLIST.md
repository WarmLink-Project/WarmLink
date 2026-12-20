# Demo and submission checklist (Maps-Ops)

## A. State before every take
```
python scripts/seed_demo_data.py --reset --yes
python scripts/e2e.py --base-url https://YOUR-API-URL --access-code YOUR-CODE
python scripts/seed_demo_data.py --reset --yes
```
The E2E run writes data, so the second reseed puts the stack back to the clean demo state.
Fresh state: 8 requests (REQ-0001..0004 and REQ-0008 approved, REQ-0005 and 0006 pending, REQ-0007 rejected), 3 depots, inventory 90 blankets, 50 clothes, 130 food. No allocations, no deliveries.

Backup state (volunteer and map sections only): `python scripts/seed_demo_data.py --reset --yes --with-deliveries`

## B. Environment
- [ ] Table names set as env vars (`REQUESTS_TABLE`, `DONATIONS_TABLE`, `INVENTORY_TABLE`, `ALLOCATIONS_TABLE`, `DELIVERIES_TABLE`, `AUDIT_TABLE`, `IDEMPOTENCY_TABLE`, `COUNTERS_TABLE`) and AWS credentials for the dev account
- [ ] Reset refuses table names containing "prod". Check you point at the dev stack
- [ ] Demo access code ready, never shown on screen
- [ ] Six accounts log in (E2E preflight confirms)

## C. Manual UI checks (the script cannot do these)
- [ ] E2E-01 requester submits through the UI
- [ ] E2E-03 image upload shows a preview, then AI fills the form
- [ ] E2E-04 with Bedrock disabled, the form still works and says extraction is unavailable
- [ ] E2E-17 mobile width: request form, map and volunteer screen usable at 390 px

## D. Recording
- [ ] 1920x1080, browser zoom 100%, bookmarks bar hidden, notifications off
- [ ] Record with OBS or Windows Game Bar (Win+Alt+R). Record the voice-over separately if the room is noisy
- [ ] Prepare a proof photo (JPEG or PNG, under 5 MB) and an evidence photo on the desktop
- [ ] Rehearse twice with a timer. Target 3:00
- [ ] Trim to 3:00 or less, export MP4 1080p

## E. Final submission (Sun 20 Dec)
- [ ] `architecture.png` and `architecture.svg` from `docs/demo/` attached
- [ ] Video uploaded, link opens in a private window
- [ ] README states: demo auth is not production identity (Cognito would be used)
- [ ] No secrets, no `.env`, no temporary stubs (`frontend/src/constants/enums.js`, `backend/common/enums.py`) committed. Backend's generated files replace them
- [ ] Last full E2E run: no FAIL (E2E-13, 14, 16 must PASS)
