#!/usr/bin/env bash
# Create labels + issues on GitHub. Run once from the repo root: bash scripts/create_issues.sh
# Needs GitHub CLI: https://cli.github.com  then `gh auth login`. Skips titles that already exist.
set -euo pipefail
existing="$(gh issue list --state all --limit 500 --json title -q '.[].title')"
label() { gh label create "$1" --color "$2" --force >/dev/null; }
issue() {  # title body labels
  if grep -Fxq -- "$1" <<<"$existing"; then echo "skip: $1"; return; fi
  gh issue create --title "$1" --body "$2" --label "$3" >/dev/null && echo "created: $1"
}
label check-in-2 b60205; label core 0e8a16; label stretch c5def5
label owner:solomon ededed
label owner:abdi ededed
label owner:evans ededed
label owner:pearl ededed
label owner:phidel ededed
label area:db 5319e7
label area:data 0e8a16
label area:eval fbca04
label area:engine 1d76db
label area:deploy 006b75
label area:security b60205
label area:frontend d93f0b
label area:backend 0052cc
issue 'DB: core indexes and unique constraints' 'Uncomment and apply `database/schema.sql` from `init_db.py`.

- [ ] Indexes: booking_request(status, created_at), patient(phone), queue_ticket(lane_id, status, issued_at)
- [ ] Partial unique index: one **confirmed** request per slot
- [ ] Ticket number unique per lane per day: `CREATE UNIQUE INDEX ... (lane_id, number, date(issued_at))` (an expression index, because SQLite doesn'"'"'t allow expressions in a table UNIQUE)
- [ ] `init_db` applies schema.sql + views.sql after `create_all`

Files: `database/schema.sql`, `backend/app/models.py`, `backend/app/init_db.py`. README §12.' 'owner:solomon,area:db,check-in-2'
issue 'DB: phone normaliser to E.164 + tests' 'Implement `backend/app/phone.py::to_e164` (07xx, 01xx, 2547xx, +2547xx, spaces, dashes). Return None if invalid.

Used by Evans (parser) and Phidel (webhook, check-in), so this **blocks them**. Add pytest cases.' 'owner:solomon,area:db,check-in-2'
issue 'DB: insert-only audit log' 'Add triggers that abort UPDATE/DELETE on `audit_log` (see `database/schema.sql`). Add a test that proves an update fails. README §12 rules.' 'owner:solomon,area:db,core'
issue 'DB: views v_inbox, v_queue_waiting, v_queue_metrics' '`database/views.sql`: age in minutes + SLA colour, waiting position per lane, median wait / served per hour / no-shows by lane. Used by Phidel'"'"'s dashboard and inbox.' 'owner:solomon,area:db,core'
issue 'DB: nightly backup script' '`scripts/backup.sh` using `sqlite3 .backup`, dated files in `backups/`, prune old ones.' 'owner:solomon,area:db,core'
issue 'DB (stretch): stretch tables' 'LAB_TEST, TEST_EVENT, CAMP, CAMP_REFERRAL, CALL_ATTEMPT, FACILITY, TRANSFER (README §12). **Only after the scope gate.** No result values ever stored.' 'owner:solomon,area:db,stretch'
issue 'Data: fixture generator (seed DB)' '`database/seed/generate_fixtures.py --seed 42`. **Fictional only.**

- [ ] 300 patients, names from many Kenyan communities, fictional numbers
- [ ] 4 clinics + lanes from `config/queue.yaml`, 6 counters, 2 weeks of slots
- [ ] Staff for every role, PINs 1111..5555 **hashed**
- [ ] Hand the seeded DB to Phidel' 'owner:abdi,area:data,check-in-2'
issue 'Data: Wanjiru demo story seeded' 'Seed the README §26 demo: Wanjiru'"'"'s Kiswahili SMS, a free Tue 09:00 DIAB slot, ticket D007, a '"'"'maumivu ya kifua'"'"' urgent message, and a '"'"'no bleeding'"'"' check message.' 'owner:abdi,area:data,core'
issue 'Eval: 150 labelled messages' '`eval/messages_labelled.jsonl` (format in `eval/README.md`). EN/SW/Sheng/mixed, typos, missing phones, relative dates, planted danger + negated danger. Claude may draft; **a person checks every label**. Hand to Evans.' 'owner:abdi,area:eval,core'
issue 'Eval: day replay (200 requests, 150 arrivals)' '`eval/day_replay.json`: one simulated day for dropped requests, median time to confirm, median/longest wait.' 'owner:abdi,area:eval,core'
issue 'Eval: scoring functions in run_eval.py' 'Per-field accuracy, exact-match rate, danger recall, false-urgent rate. Output markdown that Evans writes to `reports/accuracy.md`.' 'owner:abdi,area:eval,core'
issue 'Engine: Claude request parser' 'Implement `services/parser.py::parse_request` per README §14.3 (forced tool use, `claude-haiku-5-5` from env). Send **only message text + today'"'"'s date**. Return None when disabled/unreachable so the request goes to `needs_manual`.' 'owner:evans,area:engine,check-in-2'
issue 'Engine: danger-word safety net' '`services/danger.py`: normalise (lowercase, strip punctuation, collapse repeats), whole-word/phrase match from `config/danger_words.yaml`, negation window -> `check` (never dropped), combine with Claude `urgency_hint`. Unit tests incl. '"'"'no bleeding'"'"', '"'"'sina maumivu ya kifua'"'"', '"'"'damuuu'"'"'.' 'owner:evans,area:engine,check-in-2'
issue 'Engine: SLA colours from config' '`services/sla.py::sla_colour` reading `config/sla.yaml` (amber 60, red 120). No hard-coded thresholds.' 'owner:evans,area:engine,core'
issue 'Engine: queue ordering + wait estimate' '`services/queue_engine.py`: urgent -> every Nth call longest walk-in -> priority -> booked within grace -> oldest walk-in. Recall limit. Wait estimate. **Pure functions + unit tests.** README §8.3.' 'owner:evans,area:engine,core'
issue 'Decide: lanes for PAED / DENTAL / EYE' 'Parser can return PAED, DENTAL, EYE but `config/queue.yaml` has only 4 lanes. Agree with team: add lanes or map to GOPD. Update config + parser + seed.' 'owner:evans,area:engine,core'
issue 'Eval: regex baseline + accuracy report' '`parse_request_regex` baseline; wire `eval/run_eval.py`; tune; generate `reports/accuracy.md` (Claude vs regex, then hold-out once at the end).' 'owner:evans,area:eval,core'
issue 'Deploy: Docker + run_offline + LAN test' 'Finish `deploy/`: SPA fallback in `main.py` (so /display loads on refresh), seed only in demo mode, persist DB volume. Test from a second laptop over the LAN.' 'owner:evans,area:deploy,core'
issue 'Security checklist before freeze' 'README §15: pip-audit, npm audit, gitleaks clean; CORS locked; `/dev/simulate-sms` only in DEMO_MODE; `.env` never committed.' 'owner:evans,area:security,core'
issue 'Engine (stretch): tat, risk, matching, transfer' '**Only after the scope gate.** README §9-11.' 'owner:evans,area:engine,stretch'
issue 'UI: design tokens, layout, EN/SW toggle' 'Calm palette, large readable type, high-contrast TV board. Role-aware nav. English/Kiswahili label toggle. Use the frontend-design plugin.' 'owner:pearl,area:frontend,core'
issue 'UI: Login with PIN + role' 'PIN pad -> `api.login` -> keep token **in memory** (`setToken`) -> route by role.' 'owner:pearl,area:frontend,core'
issue 'UI: Inbox' 'TimerBadge, urgent/check pinned on top, filters, waiting counter, **Simulate SMS** button (demo mode). Works on mocks now (`VITE_USE_MOCKS=true`).' 'owner:pearl,area:frontend,check-in-2'
issue 'UI: Request detail + SlotPicker + Confirm' 'Raw message, parsed fields with **low-confidence highlights** (editable), free slots, Confirm and send SMS / Decline. README §7.3 mock-up. Nothing books without the staff click.' 'owner:pearl,area:frontend,check-in-2'
issue 'UI: Check-in + ticket print' 'Find booking by phone or add walk-in, issue ticket, `TicketPrint` (58/80 mm print CSS), set priority.' 'owner:pearl,area:frontend,core'
issue 'UI: Counter screen' 'Call next, Recall, Skip, Start, Done for a selected room.' 'owner:pearl,area:frontend,core'
issue 'UI: Display board live' 'WebSocket (`api/ws.ts`) with polling fallback, chime + spoken EN/SW announcement. **Ticket codes only, never names.**' 'owner:pearl,area:frontend,core'
issue 'UI: Dashboard + Audit log' 'Headline metrics and the audit table.' 'owner:pearl,area:frontend,core'
issue 'Eval: 30 hold-out messages (Pearl only)' '`eval/messages_holdout.jsonl`. Write **without looking at the parser prompt**. Don'"'"'t share until the final eval run.' 'owner:pearl,area:eval,core'
issue 'Playwright smoke test + 2-minute video' 'Smoke test of the main flow. Record the video with Evans by 05:00 (README §26).' 'owner:pearl,area:frontend,core'
issue 'API: freeze contract v1' 'Review `backend/app/schemas.py` (draft) against README §13, freeze it, keep `frontend/src/api/types.ts` in sync. Announce to Pearl.' 'owner:phidel,area:backend,check-in-2'
issue 'API: inbox endpoints on the DB' 'Replace mocks in `routers/requests.py`: create (save -> danger.scan -> parser -> needs_manual fallback), list (pinned, filters, SLA), get, patch, reparse, decline. Duplicate phone within 24 h grouped.' 'owner:phidel,area:backend,check-in-2'
issue 'API: confirm flow + confirmation SMS' '`POST /requests/{id}/confirm`: staff action only, book slot, **block double booking**, status confirmed, audit, send SMS in patient'"'"'s language (`services/sms.py`, sandbox).' 'owner:phidel,area:backend,check-in-2'
issue 'API: inbound SMS webhook + Simulate SMS' '`/webhooks/sms` (Africa'"'"'s Talking fields only, rate-limited) and `/dev/simulate-sms` (DEMO_MODE only), same pipeline as create.' 'owner:phidel,area:backend,check-in-2'
issue 'API: auth with hashed PINs and roles' '`auth.py`: bcrypt PINs, signed tokens (8 h), enforce role on **every** route.' 'owner:phidel,area:backend,core'
issue 'API: audit writer on every action' 'Implement `audit.write_audit` and call it on every create/update/confirm/call/escalate/transfer. Before/after in details.' 'owner:phidel,area:backend,core'
issue 'API: queue endpoints + WebSocket broadcast' 'check-in (lane prefix + daily number), call-next via `queue_engine`, recall/skip/start/done/priority; broadcast via `ws.hub` on every change.' 'owner:phidel,area:backend,core'
issue 'API: display, dashboard, audit, health on real data' 'Display returns codes only; dashboard from Solomon'"'"'s views; health probes Claude/AT.' 'owner:phidel,area:backend,core'
issue 'Tests: core pytest suite' 'Confirm flow; double booking blocked; ticket ordering; display has no names; audit written; works with CLAUDE_ENABLED=false and SMS_ENABLED=false.' 'owner:phidel,area:backend,core'
echo "Done."
