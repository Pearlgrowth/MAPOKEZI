# Mapokezi — Phidel's Backend Build Guide

> **Purpose.** This is the single source of truth for how **Phidel (backend)** builds his
> slice of Mapokezi, in phases, without drifting or hallucinating. Claude Code reads this
> at the start of every backend work session. If anything here conflicts with `CLAUDE.md`
> or `README.md`, **those win** — update this file to match, never the reverse.
>
> **Owner:** Phidel · **Role:** Backend (FastAPI app, routers, schemas, auth, audit, WebSocket, SMS webhook) · **Scope:** README §20.5
> **Last verified against repo:** 2026-11-29, branch `main` after the `solomon-backend` merge (commit `f41a743`).

---

## 0. How to use this guide (anti-hallucination contract)

Before writing any backend code, Claude **must**:

1. **Re-read the source of truth, never guess it.** The authoritative files are listed in §4.
   Open `database/schema.sql` and `backend/app/models.py` before touching anything that reads
   or writes the DB. Open README §13 before adding or changing an endpoint.
2. **Match README §13 exactly.** Do not invent endpoints, paths, verbs, or field names.
   The base path is `/api/v1`. Every endpoint, its method, and its role are fixed in §13 / §7.
3. **Keep `backend/app/schemas.py` and `frontend/src/api/types.ts` in sync.** If you change a
   response shape, change both in the same PR.
4. **Never hard-code thresholds.** SLA, queue, danger words, turnaround, risk all live in
   `config/*.yaml`, read via `config.load_rules(<name>)`.
5. **Build one phase at a time.** Finish a phase's "Done when" checklist and its verify command
   before starting the next. Use `/clear` between phases to keep context clean.
6. **Run the tests after every phase.** `pytest backend/tests -q`. Red tests are not "done".
7. **If a fact isn't in the repo or this guide, say so — do not invent it.** No fabricated
   endpoints, PINs, model fields, or library APIs. Use **context7 MCP** for library docs.

### The six non-negotiable rules (from `CLAUDE.md`) — every phase obeys these
1. **Fictional data only.** Never real names, phones, or patient data.
2. **Staff decide.** No code books, calls a ticket, escalates, transfers, or sends SMS without a staff action.
3. **Never store or show test result values.** Status only.
4. **Audit everything.** Every create, update, confirm, call, escalate, transfer writes an audit row.
5. **Claude gets message text only** — never database records.
6. **Display board shows ticket codes only**, never names. Core must run with `CLAUDE_ENABLED=false` / `SMS_ENABLED=false`.

---

## 1. What we are building (one paragraph)

A staff-first booking inbox + check-in queue for Guru Nanak Ramgarhia Sikh Hospital. A request
arrives (SMS/web/phone/simulated) → Claude drafts structured fields (staff check highlights) →
staff pick a free slot and confirm → confirmation SMS → patient arrives, checks in, gets a
numbered ticket → fair queue + display board → called to a room → seen. **Every action is
confirmed by a person and written to an insert-only audit log.** Core (Modules A + B) must be
excellent; stretch (C result status, D camp tracker, E transfer) only after the scope gate.

---

## 2. Current repo state (verified — do not assume beyond this)

**Done and merged into `main`:**
- `database/schema.sql`, `database/views.sql` — full schema (19 tables + `v_inbox`,
  `v_queue_waiting`, `v_queue_metrics`). Matches README §12. Insert-only audit triggers,
  slot-sync triggers, partial unique indexes (one booking per slot; one ticket per lane per
  Nairobi day).
- `backend/app/models.py` — SQLAlchemy 2.0 models mirroring the schema.
- `backend/app/db.py` — `make_engine`, `get_session` (FastAPI dep), `session_scope` (scripts),
  SQLite pragmas (`foreign_keys=ON`, WAL, busy_timeout).
- `backend/app/init_db.py` — builds the DB from `schema.sql` + `views.sql`. Use this, **never**
  `Base.metadata.create_all`.
- `backend/app/phone.py` — `normalise_phone` / `try_normalise_phone` / `mask_phone`. E.164 KE.
- `backend/app/config.py` — `Settings` from `.env`; `load_rules("sla"|"queue"|...)` from YAML. **Complete.**
- `backend/tests/test_database.py` — 26 tests (24 pass; the 2 failures are a Nairobi-midnight
  boundary artifact in the queue-view tests, not a bug — see §9).

**Scaffold stubs that Phidel must flesh out (currently return mocks / raise `NotImplementedError`):**
- `backend/app/schemas.py` — **DRAFT** API contract v1. Already shaped to §13. Freeze it in Phase 1.
- `backend/app/auth.py` — returns a fixed admin user. Real auth = Phase 2.
- `backend/app/audit.py` — `write_audit()` raises `NotImplementedError`. Implement in Phase 2.
- `backend/app/ws.py` — WebSocket hub stub. Phase 4.
- `backend/app/routers/*.py` — return `mocks.py` data. Replace with real DB queries, phases 3–5.
- `backend/app/main.py` — app wiring is done (`/api/v1`, routers, CORS, WS route, SPA mount).

**Owned by others (do not rewrite; wire them in):**
- Evans — `services/parser.py`, `danger.py`, `sla.py`, `queue_engine.py`, `sms.py` (+ stretch).
- Abdi — `database/seed/generate_fixtures.py`, eval sets.
- Pearl — `frontend/`.
- Solomon — everything in §2 "Done".

---

## 3. Tooling — install once, use every session

All of these are **already installed** (verify with `claude plugin list` and `claude mcp list`).
After any new install, run `/reload-plugins` or restart the session.

### Plugins (Claude Code)
| Plugin | Use it for |
|---|---|
| **pyright-lsp** | Live type errors in FastAPI routes, Pydantic v2, SQLAlchemy 2.0. Keep it green. |
| **typescript-lsp** | Type errors in the React/TS frontend (Pearl). |
| **security-guidance** | Warns on secrets, injection, unsafe auth/webhook/token patterns as you code. |
| **pr-review-toolkit** | Pre-merge agents: `silent-failure-hunter`, `type-design-analyzer`, `pr-test-analyzer`, `code-reviewer`. Run before asking Evans to merge. |
| **feature-dev** | Plan→build→review a non-trivial feature (`code-architect`, `code-explorer`, `code-reviewer`). |
| **ponytail** | Smallest-change / YAGNI mode. `/ponytail-review`, `/ponytail-audit`. Don't over-engineer. |
| **commit-commands** | Clean commits + PRs (`/commit`, `/commit-push-pr`). |
| **frontend-design** | Distinctive UI (Pearl). |
| **document-skills** | `xlsx` for camp lists / eval data (Abdi). |
| **example-skills** | Includes **webapp-testing** (Playwright-based local app testing). |

### Skills (invoke by name)
- `/code-review` (built-in) — review the diff for correctness before merge.
- `/simplify` — quality cleanup (not bug-hunting).
- `security-review` — full security pass of pending changes before hand-in.
- `pr-review-toolkit:review-pr` — comprehensive multi-agent PR review.
- `ponytail`, `ponytail-review`, `ponytail-audit` — lazy-senior-dev discipline.

### MCP servers
| MCP | Use it for |
|---|---|
| **context7** | **Always** fetch live docs here before using a library API (FastAPI, SQLAlchemy 2.0, Pydantic v2, Anthropic SDK, africastalking). Don't trust memory. |
| **github** | Issues, PRs, branches, secret scanning (`run_secret_scanning`). Authenticated as `tariq926`. |
| **playwright** | Drive real screens to verify the UI / demo flow end to end. |

### CLI tools the README security checklist requires (install into the project venv)
```bash
pip install pip-audit ruff        # dependency CVE scan + lint/format
# gitleaks: download the binary from https://github.com/gitleaks/gitleaks/releases
```
- `pip-audit` — no high-severity dependency CVEs (Definition of Done).
- `ruff check backend && ruff format backend` — lint + format.
- `gitleaks detect` — no secrets in history.
- `npm --prefix frontend audit` — frontend deps (Pearl/Evans).

---

## 4. Source-of-truth map (open these before coding)

| Question | Authoritative file |
|---|---|
| What columns/constraints exist? | `database/schema.sql` (then `backend/app/models.py` mirrors it) |
| What endpoints/shapes exist? | `README.md` §13 → `backend/app/schemas.py` (+ `frontend/src/api/types.ts`) |
| What are the SLA / queue / danger thresholds? | `config/sla.yaml`, `config/queue.yaml`, `config/danger_words.yaml` via `config.load_rules()` |
| How is a phone normalised? | `backend/app/phone.py` (`normalise_phone`) |
| What are the statuses / lifecycle? | README §6.3 (request), §8.2 (ticket); schema `CHECK` constraints |
| How does the parser behave? | README §14; `backend/app/services/parser.py` (Evans) — returns dict or `None` (offline) |
| What does the demo show? | README §26 (Wanjiru, one patient, message → room) |

---

## 5. Phased build plan (Phidel)

> Branch per phase with the `api/` prefix (e.g. `api/contract-v1`, `api/inbox`). Small PRs.
> `/code-review` before asking **Evans** to merge to `main`. Checkpoints are README §21.

### Phase 0 — Environment up (before anything)
- **Goal:** backend boots, DB builds, seed loads, `/docs` renders.
- **Steps:**
  1. `python -m venv .venv && source .venv/bin/activate`
  2. `pip install -r backend/requirements.txt`
  3. `cp .env.example .env` and fill `ANTHROPIC_API_KEY` (or set `CLAUDE_ENABLED=false`).
  4. `python -m backend.app.init_db`
  5. `python database/seed/generate_fixtures.py --seed 42` *(needs Abdi's fixtures; skip if not ready)*
  6. `uvicorn backend.app.main:app --reload` → open http://localhost:8000/docs
- **Done when:** `/docs` lists the routers and `/api/v1/health` returns 200.

### Phase 1 — Freeze API contract v1  *(Check-in 1, 10:30 PM)*
- **Goal:** Pearl can build against a frozen contract. **This is Phidel's first hand-off.**
- **Files:** `backend/app/schemas.py`, `frontend/src/api/types.ts` (keep in sync), `backend/app/mocks.py`.
- **Steps:** Reconcile every model in `schemas.py` against README §13 and §7.3/§8. Confirm each
  core endpoint in §13.1 has a request + response model. Ensure `DisplayOut` carries **codes only**.
  Then announce the freeze to Pearl.
- **Rules in play:** #6 (display codes only). **Tools:** `type-design-analyzer`, context7 (Pydantic v2).
- **Done when:** `/docs` shows every §13.1 endpoint with typed request/response; `types.ts` matches.

### Phase 2 — Auth + audit foundation
- **Goal:** real staff login, role checks, and a working insert-only audit writer. Everything
  after this depends on both.
- **Files:** `backend/app/auth.py`, `backend/app/audit.py`, `routers/auth.py`.
- **Steps:**
  1. `auth.py`: hash PINs (`passlib[bcrypt]`), `POST /auth/login` returns a signed token
     (expires 8 h) with role; `current_staff()` decodes/verifies it; `require_role(*roles)`
     **actually enforces** (403 on mismatch). Demo PINs: reception `1111`, counter `2222`,
     nurse `3333`, lab `4444`, admin `5555` (fictional).
  2. `audit.py`: implement `write_audit(db, staff_id, action, entity, entity_id, details)` →
     insert an `AuditLog` row. `details` holds `{"before":…, "after":…}` where relevant. Never
     update/delete (the DB trigger enforces it too).
- **Rules in play:** #4 (audit), #2 (staff identity on every action). **Tools:** `security-guidance`, `silent-failure-hunter`.
- **Done when:** login returns a token; a protected route rejects a wrong role; a test asserts an audit row is written.

### Phase 3 — Booking inbox API (Module A)  *(Check-in 2, 12:30 AM — the big one)*
- **Goal:** Module A end to end: simulated SMS → Claude draft → slot → confirm → SMS (sandbox).
- **Files:** `routers/requests.py`, `routers/slots.py`, `routers/webhooks.py`, `routers/dev.py`,
  wire `services/parser.py`, `services/danger.py`, `services/sms.py` (Evans).
- **Endpoints (README §13.1):** `GET/POST /requests`, `GET/PATCH /requests/{id}`,
  `POST /requests/{id}/reparse|confirm|decline`, `GET /slots`, `POST /webhooks/sms`,
  `POST /dev/simulate-sms` (DEMO_MODE only).
- **Steps:**
  1. Inbound (webhook/simulate/web/phone): save raw request `status='new'`; run danger scan
     (`danger.py`, offline-safe); if `CLAUDE_ENABLED`, call `parser.parse_request(text, today)`
     → `drafted`, else `needs_manual`. **Send Claude message text only.**
  2. Inbox list from `v_inbox` (age + SLA colour, urgent/check pinned). Duplicate check: same
     `from_phone` within 24 h → group via `duplicate_of_id`, don't double-book.
  3. `confirm`: book `slot_id` (DB unique index blocks double booking), `status='confirmed'`,
     `write_audit`, then `sms.py` confirmation in the patient's language. **Staff action only.**
  4. `decline`: requires a reason; `write_audit`.
- **Rules in play:** #1–#6 all apply. Offline fallback must keep the inbox working.
- **Done when:** a simulated SMS becomes a draft, a slot confirm books exactly once (second
  attempt on the same slot fails), an SMS is logged, audit rows exist, and it all works with
  `CLAUDE_ENABLED=false` (request lands as `needs_manual`).

### Phase 4 — Check-in queue API (Module B)  *(2:30 AM)*
- **Goal:** check-in, tickets, counter calls, display board, live updates.
- **Files:** `routers/queue.py`, `routers/display.py`, `backend/app/ws.py`, wire `services/queue_engine.py` (Evans).
- **Endpoints:** `POST /queue/checkin`, `GET /queue/{lane}`, `POST /queue/counters/{id}/call-next`,
  `POST /queue/tickets/{id}/recall|skip|start|done`, `PATCH /queue/tickets/{id}/priority`,
  `GET /display`, `WS /ws/queue`.
- **Steps:**
  1. Check-in issues a ticket (booked via `booking_request_id`, or walk-in). Display code =
     lane prefix + zero-padded number (e.g. `D007`). Unique per lane per Nairobi day (DB enforces).
  2. `call-next` asks `queue_engine` for the next ticket by the §8.3 rule (urgent → anti-starvation
     every Nth → priority → booked-in-grace → oldest walk-in). Recall max 3 → `no_show`.
  3. Broadcast every change over `ws.py` to all screens; fall back to 3 s polling if WS fails.
  4. `GET /display` returns **codes only** (`DisplayOut`). Verify no names/phones leak.
  5. Wait estimate from `v_queue_metrics` recent median service time ÷ open counters.
- **Rules in play:** #2 (staff presses call), #4 (audit call/recall/skip/start/done), #6 (board codes only).
- **Done when:** check-in prints a code, counter calls advance per the rule, the board shows
  "Now serving …, Room N" with next-up codes, and a `display` response contains no PII.

### Phase 5 — Dashboard + audit read endpoints
- **Goal:** headline metrics and the audit log screen's data.
- **Files:** `routers/dashboard.py`, `routers/audit.py`, `routers/health.py`.
- **Endpoints:** `GET /dashboard` (admin), `GET /audit?entity=&from=` (admin), `GET /health`.
- **Done when:** dashboard returns waiting requests, median time to confirm, dropped requests,
  median wait, served/hour; `/health` reports Claude + SMS reachability and `demo_mode`.

### Phase 6 — Tests + hardening  *(by 4:15 AM freeze)*
- **Goal:** the backend Definition of Done.
- **pytest (README §20.5):** confirm flow; **double booking blocked**; ticket ordering;
  **reception role cannot reach result values**; **audit row written** on each data change;
  `/dev/simulate-sms` 404/403 unless `DEMO_MODE=true`.
- **Hardening:** role check on **every** route; Pydantic validation on every input; SQLAlchemy
  only (no raw string SQL); CORS restricted to `settings.origins`; webhook accepts only expected
  fields; secrets only in `.env`.
- **Serve frontend:** `npm --prefix frontend run build` then confirm FastAPI serves `frontend/dist`
  (SPA fallback so `/display` loads on refresh — TODO in `main.py`).
- **Scans:** `ruff check backend`, `pip-audit`, `gitleaks detect`, `npm --prefix frontend audit`.
- **Done when:** all core tests green (mind the midnight caveat §9), scans clean, one-command LAN run works.

### Phase 7 — Stretch routers *(only after the scope gate says yes)*
- `routers/results.py`, `routers/camps.py`, `routers/transfers.py` per README §13.2 / §9–§11.
  **Result status = status only, never values.** Transfers = consent + sign (Ed25519) + encrypt
  (X25519) via Evans's `transfer.py`. Do not start before Module B passes check-in 2.

### Phase 8 — Demo + pitch *(freeze → 5:00 AM)*
- No new features. Bug fixes, screenshots, README, `reports/accuracy.md` present. Rehearse the
  §26 demo (Wanjiru). Phidel + Evans lead the finals pitch.

---

## 6. API contract quick reference (README §13.1 — core, must match exactly)

Base `/api/v1`. Roles in brackets.

```
POST /auth/login                      (all)        PIN → token
GET  /requests?status=&priority=      (reception)  inbox list + SLA colour
POST /requests                        (reception)  create (web/phone)
GET  /requests/{id}                   (reception)  detail + parsed draft
PATCH /requests/{id}                  (reception)  edit parsed fields
POST /requests/{id}/reparse           (reception)  re-run Claude parser
POST /requests/{id}/confirm           (reception)  book slot_id, send SMS
POST /requests/{id}/decline           (reception)  decline with reason
GET  /slots?clinic=&from=&to=         (reception)  free slots
POST /webhooks/sms                    (system)     Africa's Talking inbound
POST /dev/simulate-sms                (admin)      inject fake SMS (DEMO_MODE only)
POST /queue/checkin                   (reception)  issue ticket
GET  /queue/{lane}                    (recept/counter) waiting list + positions
POST /queue/counters/{id}/call-next   (counter)    call next by rule
POST /queue/tickets/{id}/recall       (counter)
POST /queue/tickets/{id}/skip         (counter)
POST /queue/tickets/{id}/start        (counter)
POST /queue/tickets/{id}/done         (counter)
PATCH /queue/tickets/{id}/priority    (reception)  set priority/urgent
GET  /display                         (public LAN) ticket codes only
WS   /ws/queue                        (all screens) live updates
GET  /dashboard                       (admin)      headline metrics
GET  /audit?entity=&from=             (admin)      audit log
GET  /health                          (system)     liveness + Claude/SMS reachability
```

---

## 7. Git workflow (README §25)
- Branch `api/<thing>` off `main`. Small PRs, merged often.
- `/code-review` (and for bigger changes `pr-review-toolkit:review-pr`) before asking **Evans** to merge.
- Commit style: `feat(api): add confirm endpoint`, `fix(api): block double booking`.
- **Never commit `.env` or real data.** `mapokezi.db` is gitignored (rebuild via `init_db`).
- Evans owns merges to `main` and the code freeze.

## 8. Backend Definition of Done (subset of README §30)
- [ ] Core Modules A + B work end to end on fictional data.
- [ ] Every data-changing action writes an audit entry (tested).
- [ ] Double booking of a slot is impossible (tested).
- [ ] `/display` exposes ticket codes only (tested).
- [ ] Core works with `CLAUDE_ENABLED=false` and `SMS_ENABLED=false`.
- [ ] Role enforced on every route; `/dev/*` gated by `DEMO_MODE`.
- [ ] `pip-audit`, `ruff`, `gitleaks`, `npm audit` clean of high-severity issues.
- [ ] Runs with one command on a second laptop over the LAN.

## 9. Known gotcha — the Nairobi-midnight test failures
`test_v_queue_waiting_positions` and `test_v_queue_metrics` fail **only when the suite runs across
Nairobi midnight** (the hackathon runs 21:00–05:00 EAT). The queue views filter to "today
(Nairobi)" via `date(issued_at,'+3 hours') = date('now','+3 hours')`; tickets placed "an hour ago"
fall on the previous Nairobi day and are correctly excluded, so the test sees zeros. **The views
are correct.** Fix is to pin a fixed clock (freeze/monkeypatch `now`) in those two tests — flag to
Solomon. Do not "fix" the views.

## 10. Hard DON'Ts (will lose us the hackathon)
- ❌ Auto-booking, auto-calling, auto-SMS, auto-escalation, or auto-transfer (rule #2).
- ❌ Storing or returning any lab **result value** (rule #3).
- ❌ Sending DB records to Claude — message text only (rule #5).
- ❌ Names/phones on `/display` (rule #6).
- ❌ Hard-coded thresholds (use `config/*.yaml`).
- ❌ `Base.metadata.create_all` — always `init_db`.
- ❌ Inventing endpoints/fields not in README §13.
- ❌ Real patient data, real phone numbers, real names.
