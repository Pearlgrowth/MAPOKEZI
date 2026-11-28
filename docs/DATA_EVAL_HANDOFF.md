# Abdi data and evaluation handoff

Branch: data/abdi-core. All data in the committed fixtures and replay is fictional.
No database, holdout, key, or generated accuracy report is committed.

## Phidel — seeded database and demo flow

Initialize and seed from the repository root with DEMO_MODE=true:

~~~bash
python -m backend.app.init_db
python database/seed/generate_fixtures.py --seed 42
~~~

Reset is explicit and allowed only for a generator-marked, unchanged SQLite demo
database with demo mode enabled:

~~~bash
python database/seed/generate_fixtures.py --seed 42 --reset
~~~

Optional isolated path: pass --database-url sqlite:////tmp/mapokezi-demo.db. The default
uses the project's DATABASE_URL setting (sqlite:///./mapokezi.db by default, resolved
from the repository root). The seed manifest is:

- 300 patients; phones are unique E.164 strings using Kenya +2547 or +2541 prefixes.
- 5 staff, 4 clinics, 4 configured lanes, 6 counters, 360 slots on 10 weekdays.
- 3 booking requests and 6 queue tickets; each seed operation adds one fixture marker to the append-only audit log.
- Seed 42 Wanjiru slot: ID 10, DIAB, Tuesday 1 December 2026 at 09:00, initially free.
- Wanjiru request: patient ID 1, request ID 1, status drafted, raw message as in README section 26.
- Danger examples: request ID 2 contains maumivu ya kifua and priority urgent; request ID 3 contains “No bleeding” and priority check.
- DIAB tickets D001–D006 are dated 29 November 2026; D007 is deliberately absent. A functioning same-day DIAB check-in should allocate D007.

PIN-to-role mapping (bcrypt hashes only): 1111 reception; 2222 counter; 3333 nurse;
4444 lab; 5555 admin. Synthetic phone numbers may be assigned to subscribers. Keep
SMS disabled or use the Africa's Talking sandbox.

Schema dependency: the generator uses the current SQLAlchemy models and shared Base
metadata. It creates core tables, but does not apply Solomon's pending indexes, views,
or SQL triggers. Phidel's queue check-in endpoint is currently a TODO; after it is
implemented, verify the naturally allocated D007 against this seeded data.

The reset guard refuses non-demo settings, unmarked populated databases, and any DB
whose generated baseline has changed. It does not drop tables. Use a fresh local demo
database if the current one has been used or edited.

## Evans — evaluation and engine integration

Committed inputs: eval/messages_labelled.jsonl (150 records, all review pending),
eval/day_replay.json (200 requests, 150 arrivals and derived paired outcomes),
eval/generate_day_replay.py, eval/replay_sim.py, and eval/run_eval.py.

Run during development after the parser/danger functions are available:

~~~bash
python eval/run_eval.py --set messages --parser both --allow-unreviewed --out /tmp/mapokezi-eval-draft.md
python eval/run_eval.py --set replay --out /tmp/mapokezi-replay.md
~~~

The development message report is always watermarked until every label has genuine
human review. After that review, remove --allow-unreviewed for an official run.
Message errors are exported beside the report as <set>_<parser>_errors.jsonl.
Never type results into presentation material; use only generated reports.

Required parser calls:
- parse_request(text: str, today: date) -> dict | None
- parse_request_regex(text: str, today: date) -> dict

The dictionary should include patient_name, phone, language, service, preferred_date,
preferred_time_window, is_returning_patient, reason_summary, urgency_hint,
field_confidence, and missing_fields. Runtime language labels are en, sw, mixed.
Gold Sheng remains Sheng and maps to mixed only during runtime comparison.

Required safety calls:
- danger.scan(text) -> normal | check | urgent
- danger.combine(rule_level, urgency_hint) -> normal | check | urgent

Current blockers are explicit scaffold stubs in parser.py, danger.py, phone.py, and
queue_engine.py. The scorer reports parser unavailability/exceptions and safety
exceptions without removing records. No report was generated as evidence because
the parser and danger components are unfinished and labels are pending.

Inspection handoff: queue_engine.py compiles but its choose_next and wait-estimate
functions are stubs. parser.py and danger.py are stubs; phone.py raises
NotImplementedError. The parser lists PAED, DENTAL and EYE while queue.yaml defines
only four lanes. frontend/src/api/client.ts currently has a valid confirm(id, slot_id)
signature. The holdout path is now ignored by git.

Queue regression handoff: add a test where a booked patient is later than
booked_grace_minutes. Document the fallback and prove the ticket stays in a callable
branch. In the deterministic replay, late bookings use arrival-order fallback after
urgent, staff priority, and in-window bookings; this can expose long waits.

## Pearl — independent holdout

Pearl owns eval/messages_holdout.jsonl. Do not copy or tune against the development
examples. Use the schema and label rules in eval/README.md; each of the 30 records
must carry the seven extraction labels, reason_summary, urgency_hint, danger, and
review metadata. Author without seeing the parser prompt. Before delivery, compare
normalized texts against the development set to ensure no duplicates.

The holdout path and eval/.holdout_run.lock are git-ignored. The first run hashes and
locks the supplied dataset. Later runs require --allow-holdout-rerun, are marked, and
are blocked if content changed. Do not share predictions while authoring or change
examples after the first run.

## Solomon — schema and stretch boundary

The core generator works from current ORM models; no production reset path exists and
generated databases are git-ignored. Apply / verify schema.sql initialization,
indexes, uniqueness constraints, insert-only audit triggers, and views independently.
The generator uses audit_log for a fixture marker and reset fingerprint.

Stretch is disabled because the README scope gate is unresolved and models for
laboratory tests/events, camp referrals/call attempts, facilities, and transfers have
not merged. No stretch schema or keys were added. Enable stretch only after the scope
gate and corresponding models/crypto approach are agreed.
