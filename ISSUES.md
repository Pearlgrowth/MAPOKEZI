# Mapokezi issues
Generated from the scaffold `TODO(owner)` markers. Create them on GitHub with `bash scripts/create_issues.sh` (needs the GitHub CLI `gh`, logged in).
Labels: `owner:<name>`, `area:<area>`, `check-in-2` (must work by 00:30), `core`, `stretch` (only after the scope gate).

## Solomon

### DB: core indexes and unique constraints
`area:db` `check-in-2`

Uncomment and apply `database/schema.sql` from `init_db.py`.

- [ ] Indexes: booking_request(status, created_at), patient(phone), queue_ticket(lane_id, status, issued_at)
- [ ] Partial unique index: one **confirmed** request per slot
- [ ] Ticket number unique per lane per day: `CREATE UNIQUE INDEX ... (lane_id, number, date(issued_at))` (an expression index, because SQLite doesn't allow expressions in a table UNIQUE)
- [ ] `init_db` applies schema.sql + views.sql after `create_all`

Files: `database/schema.sql`, `backend/app/models.py`, `backend/app/init_db.py`. README §12.

### DB: phone normaliser to E.164 + tests
`area:db` `check-in-2`

Implement `backend/app/phone.py::to_e164` (07xx, 01xx, 2547xx, +2547xx, spaces, dashes). Return None if invalid.

Used by Evans (parser) and Phidel (webhook, check-in), so this **blocks them**. Add pytest cases.

### DB: insert-only audit log
`area:db` `core`

Add triggers that abort UPDATE/DELETE on `audit_log` (see `database/schema.sql`). Add a test that proves an update fails. README §12 rules.

### DB: views v_inbox, v_queue_waiting, v_queue_metrics
`area:db` `core`

`database/views.sql`: age in minutes + SLA colour, waiting position per lane, median wait / served per hour / no-shows by lane. Used by Phidel's dashboard and inbox.

### DB: nightly backup script
`area:db` `core`

`scripts/backup.sh` using `sqlite3 .backup`, dated files in `backups/`, prune old ones.

### DB (stretch): stretch tables
`area:db` `stretch`

LAB_TEST, TEST_EVENT, CAMP, CAMP_REFERRAL, CALL_ATTEMPT, FACILITY, TRANSFER (README §12). **Only after the scope gate.** No result values ever stored.

## Abdi

### Data: fixture generator (seed DB)
`area:data` `check-in-2`

`database/seed/generate_fixtures.py --seed 42`. **Fictional only.**

- [ ] 300 patients, names from many Kenyan communities, fictional numbers
- [ ] 4 clinics + lanes from `config/queue.yaml`, 6 counters, 2 weeks of slots
- [ ] Staff for every role, PINs 1111..5555 **hashed**
- [ ] Hand the seeded DB to Phidel

### Data: Wanjiru demo story seeded
`area:data` `core`

Seed the README §26 demo: Wanjiru's Kiswahili SMS, a free Tue 09:00 DIAB slot, ticket D007, a 'maumivu ya kifua' urgent message, and a 'no bleeding' check message.

### Eval: 150 labelled messages
`area:eval` `core`

`eval/messages_labelled.jsonl` (format in `eval/README.md`). EN/SW/Sheng/mixed, typos, missing phones, relative dates, planted danger + negated danger. Claude may draft; **a person checks every label**. Hand to Evans.

### Eval: day replay (200 requests, 150 arrivals)
`area:eval` `core`

`eval/day_replay.json`: one simulated day for dropped requests, median time to confirm, median/longest wait.

### Eval: scoring functions in run_eval.py
`area:eval` `core`

Per-field accuracy, exact-match rate, danger recall, false-urgent rate. Output markdown that Evans writes to `reports/accuracy.md`.

## Evans

### Engine: Claude request parser
`area:engine` `check-in-2`

Implement `services/parser.py::parse_request` per README §14.3 (forced tool use, `claude-haiku-5-5` from env). Send **only message text + today's date**. Return None when disabled/unreachable so the request goes to `needs_manual`.

### Engine: danger-word safety net
`area:engine` `check-in-2`

`services/danger.py`: normalise (lowercase, strip punctuation, collapse repeats), whole-word/phrase match from `config/danger_words.yaml`, negation window -> `check` (never dropped), combine with Claude `urgency_hint`. Unit tests incl. 'no bleeding', 'sina maumivu ya kifua', 'damuuu'.

### Engine: SLA colours from config
`area:engine` `core`

`services/sla.py::sla_colour` reading `config/sla.yaml` (amber 60, red 120). No hard-coded thresholds.

### Engine: queue ordering + wait estimate
`area:engine` `core`

`services/queue_engine.py`: urgent -> every Nth call longest walk-in -> priority -> booked within grace -> oldest walk-in. Recall limit. Wait estimate. **Pure functions + unit tests.** README §8.3.

### Decide: lanes for PAED / DENTAL / EYE
`area:engine` `core`

Parser can return PAED, DENTAL, EYE but `config/queue.yaml` has only 4 lanes. Agree with team: add lanes or map to GOPD. Update config + parser + seed.

### Eval: regex baseline + accuracy report
`area:eval` `core`

`parse_request_regex` baseline; wire `eval/run_eval.py`; tune; generate `reports/accuracy.md` (Claude vs regex, then hold-out once at the end).

### Deploy: Docker + run_offline + LAN test
`area:deploy` `core`

Finish `deploy/`: SPA fallback in `main.py` (so /display loads on refresh), seed only in demo mode, persist DB volume. Test from a second laptop over the LAN.

### Security checklist before freeze
`area:security` `core`

README §15: pip-audit, npm audit, gitleaks clean; CORS locked; `/dev/simulate-sms` only in DEMO_MODE; `.env` never committed.

### Engine (stretch): tat, risk, matching, transfer
`area:engine` `stretch`

**Only after the scope gate.** README §9-11.

## Pearl

### UI: design tokens, layout, EN/SW toggle
`area:frontend` `core`

Calm palette, large readable type, high-contrast TV board. Role-aware nav. English/Kiswahili label toggle. Use the frontend-design plugin.

### UI: Login with PIN + role
`area:frontend` `core`

PIN pad -> `api.login` -> keep token **in memory** (`setToken`) -> route by role.

### UI: Inbox
`area:frontend` `check-in-2`

TimerBadge, urgent/check pinned on top, filters, waiting counter, **Simulate SMS** button (demo mode). Works on mocks now (`VITE_USE_MOCKS=true`).

### UI: Request detail + SlotPicker + Confirm
`area:frontend` `check-in-2`

Raw message, parsed fields with **low-confidence highlights** (editable), free slots, Confirm and send SMS / Decline. README §7.3 mock-up. Nothing books without the staff click.

### UI: Check-in + ticket print
`area:frontend` `core`

Find booking by phone or add walk-in, issue ticket, `TicketPrint` (58/80 mm print CSS), set priority.

### UI: Counter screen
`area:frontend` `core`

Call next, Recall, Skip, Start, Done for a selected room.

### UI: Display board live
`area:frontend` `core`

WebSocket (`api/ws.ts`) with polling fallback, chime + spoken EN/SW announcement. **Ticket codes only, never names.**

### UI: Dashboard + Audit log
`area:frontend` `core`

Headline metrics and the audit table.

### Eval: 30 hold-out messages (Pearl only)
`area:eval` `core`

`eval/messages_holdout.jsonl`. Write **without looking at the parser prompt**. Don't share until the final eval run.

### Playwright smoke test + 2-minute video
`area:frontend` `core`

Smoke test of the main flow. Record the video with Evans by 05:00 (README §26).

## Phidel

### API: freeze contract v1
`area:backend` `check-in-2`

Review `backend/app/schemas.py` (draft) against README §13, freeze it, keep `frontend/src/api/types.ts` in sync. Announce to Pearl.

### API: inbox endpoints on the DB
`area:backend` `check-in-2`

Replace mocks in `routers/requests.py`: create (save -> danger.scan -> parser -> needs_manual fallback), list (pinned, filters, SLA), get, patch, reparse, decline. Duplicate phone within 24 h grouped.

### API: confirm flow + confirmation SMS
`area:backend` `check-in-2`

`POST /requests/{id}/confirm`: staff action only, book slot, **block double booking**, status confirmed, audit, send SMS in patient's language (`services/sms.py`, sandbox).

### API: inbound SMS webhook + Simulate SMS
`area:backend` `check-in-2`

`/webhooks/sms` (Africa's Talking fields only, rate-limited) and `/dev/simulate-sms` (DEMO_MODE only), same pipeline as create.

### API: auth with hashed PINs and roles
`area:backend` `core`

`auth.py`: bcrypt PINs, signed tokens (8 h), enforce role on **every** route.

### API: audit writer on every action
`area:backend` `core`

Implement `audit.write_audit` and call it on every create/update/confirm/call/escalate/transfer. Before/after in details.

### API: queue endpoints + WebSocket broadcast
`area:backend` `core`

check-in (lane prefix + daily number), call-next via `queue_engine`, recall/skip/start/done/priority; broadcast via `ws.hub` on every change.

### API: display, dashboard, audit, health on real data
`area:backend` `core`

Display returns codes only; dashboard from Solomon's views; health probes Claude/AT.

### Tests: core pytest suite
`area:backend` `core`

Confirm flow; double booking blocked; ticket ordering; display has no names; audit written; works with CLAUDE_ENABLED=false and SMS_ENABLED=false.
