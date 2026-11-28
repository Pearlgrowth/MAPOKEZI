# Evaluation and replay operations

All committed examples and replay events are fictional. The message set is a small,
team-authored software check; it is not clinical validation, a fairness study, or
evidence of hospital impact.

## Artifacts

| File | Owner | Purpose |
|---|---|---|
| eval/messages_labelled.jsonl | Abdi | 150 development messages; currently all pending human review |
| eval/messages_holdout.jsonl | **Pearl only** | Independently authored, 30-message holdout; do not inspect while tuning |
| eval/day_replay.json | Abdi | Seeded workload events and deterministic paired FCFS/Mapokezi outcomes |
| eval/generate_messages_labelled.py | Abdi | Rebuilds the development artifact; leaves every review pending |
| eval/generate_day_replay.py | Abdi | Rebuilds the replay input and derived outcomes |
| eval/replay_sim.py | Abdi | Pure event simulation, separate from scoring and report rendering |
| eval/run_eval.py | Abdi / Evans | Validation, execution adapters, scoring and reports |

## Message record schema

Each JSONL line is one object with exactly these top-level keys:

~~~json
{
  "id": "m001",
  "text": "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, ni Wanjiru 0712 345 678",
  "today": "2026-11-28",
  "slice": "relative_date",
  "slices": ["relative_date", "routine_booking"],
  "expected": {
    "patient_name": "Wanjiru",
    "phone": "+254712345678",
    "language": "sw",
    "service": "DIAB",
    "preferred_date": "2026-12-01",
    "preferred_time_window": "morning",
    "is_returning_patient": null,
    "reason_summary": "Wants a diabetes clinic appointment",
    "urgency_hint": "none",
    "danger": "normal"
  },
  "review": {"status": "pending", "reviewer": null, "reviewed_at": null}
}
~~~

All seven extraction fields, the neutral reference summary, urgency hint, and safety
label are required. Missing values are explicit null. slice is the primary difficult
case label; slices records overlapping cases. Expected phones use +2547... or +2541...
E.164 form. Dates are strict ISO calendar dates.

### Labels and distributions

Language labels are exactly en, sw, sheng, or mixed. Safety labels are normal, check,
or urgent; urgency hints are none, possible, or likely. urgent denotes an explicitly
planted possible-emergency message for inbox routing. check denotes negated or
ambiguous danger that should stay visible for staff inspection. These labels are not
clinical triage categories, diagnoses, or advice.

The source set contains exactly 150 unique messages:

| Dimension | Counts |
|---|---|
| Language | English 45; Kiswahili 45; Sheng 30; mixed/code-switched 30 |
| Primary safety category | Routine/normal 100; negated or ambiguous/check 20; explicit possible-emergency/urgent 30 |

Overlapping slices cover relative and missing dates, missing phone/name/time, explicit
dates, new/returning/unknown status, requests for another person, typos and repeated
letters, false-positive word contexts, and parser cases for GOPD, DIAB, HTN, ANC,
PAED, DENTAL and EYE. Ethnic-looking fictional names support interface variety only;
they do not measure or imply fairness.

Current overlapping slice counts (the same record can be counted in several rows):
relative date 68; explicit date 16; missing date 16; missing phone 16; missing name
10; unspecified time 24; stated time window 76; new patient 50; returning patient 26;
unknown patient status 24; request for another person 17; typo 10; repeated letters
8; explicit possible emergency 30; negated danger 20; ambiguous danger 7; potential
false-positive word context 3; routine booking 100.

The runtime schema currently labels language as en, sw, or mixed. For scoring, gold
sheng maps to runtime mixed; the source data keeps sheng unchanged, and reports state
this mapping.

## Human review is required

Every development and holdout label must be checked by a real reviewer. Generated
records always start as pending; automation must never set reviewer metadata.
run_eval.py refuses an official message report while any record is pending. The
development-only --allow-unreviewed flag puts this exact watermark on the report:

> DRAFT — LABELS NOT HUMAN-REVIEWED — NOT FOR JUDGES.

Review each record against this checklist:

1. Confirm the text is plausible, fictional, and contains no real patient or hospital identifier.
2. Verify name and phone refer to the person being booked; normalize only a stated Kenyan number.
3. Verify language as used in the message, including code-switching and Sheng.
4. Resolve relative dates from that record's today; leave genuinely ambiguous or absent dates null.
5. Check the requested service, time window, and returning-patient status. Do not infer missing fields.
6. Ensure reason_summary repeats only the request's stated purpose, with no diagnosis, advice, or added facts.
7. Apply the routing labels cautiously: negation stays check; explicit planted possible emergencies are urgent; do not treat either as a clinical decision.
8. Only after reviewing the record, set review.status to reviewed, the real reviewer's name/identifier, and an ISO timestamp. Keep unreviewed records pending.

Validation can run while labels are pending. An official report requires every row to
have status: reviewed, a non-empty reviewer, and a valid reviewed_at. The present
artifact has **150 pending labels**; it is not ready for an official report.

## Development, holdout, and commands

From the repository root:

~~~bash
# Validate the pending development data without calling a parser
python -c "from eval.run_eval import load_jsonl, validate_messages; print(validate_messages(load_jsonl('eval/messages_labelled.jsonl')))"

# Development-only runner check; output is watermarked and errors are exported
python eval/run_eval.py --set messages --parser both --allow-unreviewed --out /tmp/mapokezi-eval-draft.md

# Official development comparison, only after every label is genuinely reviewed
python eval/run_eval.py --set messages --parser both --out reports/accuracy.md

# First holdout run, after Pearl provides her independent, reviewed file
python eval/run_eval.py --set holdout --parser claude --out reports/accuracy.md --append

# Replay report; derives paired outcomes again and checks them against the artifact
python eval/run_eval.py --set replay --out reports/accuracy.md --append
~~~

--parser both evaluates regex and Claude on the same records. parse_request(text,
today) and parse_request_regex(text, today) must return the structured fields or
null; the runner imports them lazily. null results, exceptions, invalid output, and an
unavailable module are counted and remain in extraction denominators.

Pearl owns messages_holdout.jsonl. She should author the 30 records without seeing
the parser prompt or development examples. Required row schema and labels match the
development schema; texts must not overlap after trimming/collapsing whitespace and
case-folding. The holdout file is git-ignored. The first holdout run writes
eval/.holdout_run.lock with its UTC timestamp and content SHA-256. Another run
requires --allow-holdout-rerun, is marked as a rerun, and is refused if the file's
hash changed. Do not tune from holdout predictions or edit examples after a run.

Message errors are written beside the requested report as
reports/<set>_<parser>_errors.jsonl. Each row contains only fictional text and
includes record ID, labels, prediction, confidence, slice, and error types. Reports
are generated artifacts; do not type performance numbers into slides or commit a
report unless it came from the runner.

## Metrics and denominators

Extraction scores seven fields independently: patient name, phone, language, service,
preferred date, preferred time window, and returning-patient status.

- **All-record accuracy:** correct values / all records; a gold null is a valid answer.
- **Present-field recall:** correctly extracted populated values / records with a populated gold value.
- **Null hallucination rate:** non-null predictions / records with a null gold value.
- **Whole-record exact match:** records where all seven fields match / all records.
- **High-confidence error rate:** incorrect high-confidence predictions / predictions with field confidence at least 0.90.
- Every field also has results by source language and every difficult-case slice.
- Names are trimmed, whitespace-collapsed and case-folded. Services are uppercased.
  Dates must already be ISO dates; invalid values are not repaired. Phone comparison
  uses the shared normalizer only when it is implemented and callable.

Safety is scored on the combined output of danger.scan(text) and
danger.combine(rule_level, urgency_hint), not on Claude's hint by itself:

- **Urgent recall:** gold urgent predicted urgent / all gold urgent.
- **Escalation recall:** gold urgent or check predicted urgent or check / all gold urgent or check.
- **Unsafe-normal rate:** gold urgent or check predicted normal / all gold urgent or check.
- **False-urgent rate:** gold normal predicted urgent / all gold normal.
- **False-escalation rate:** gold normal predicted urgent or check / all gold normal.
- **Negated-danger retention:** negated gold cases predicted check / all cases tagged negated_danger.
- The report also shows a full normal/check/urgent confusion matrix and safety-stage failures.

Median and P95 durations use the median and nearest-rank percentile convention,
respectively. Every duration metric reports its observed count; unresolved and
unreviewed-at-cutoff counts remain explicit.

Wilson 95% intervals communicate sampling uncertainty for proportions, especially
when counts are small. They do not correct for team-authored examples, label errors,
distribution shift, or clinical limitations. Small synthetic samples cannot establish
real-world performance.

reason_summary is not exact-matched. Review it semantically for unsupported facts,
diagnoses, or advice. Extraction exact match and safety exact match are reported
separately so an unsafe routing miss cannot hide inside field accuracy.

## Day replay assumptions

day_replay.json contains exactly 200 booking-request events and 150 patient-arrival
events for 1 December 2026, generated with seed 42026. replay_sim.py simulates the
event streams; run_eval.py renders metrics separately. The JSON stores both
event-derived policy outcomes and the scorer recomputes them to detect drift.

The generated inputs assume two request reviewers, queue counters GOPD 2 / DIAB 2 /
HTN 1 / ANC 1, a 17:00 observation cutoff, 105 booked arrivals, 45 walk-ins, 30 urgent
and 40 check requests, synthetic service durations, and the configured 15-minute
booking grace and every-third-call walk-in rule. It includes early, on-time, and
late-booked cases, plus a block of long-wait walk-ins. Late bookings stay callable
through an arrival-order fallback; Evans should add a queue-engine regression test
proving this behavior.

Confirmation times and queue waits are derived from the generated event timestamps,
staff counts, service durations and dispatch rules. Unconfirmed requests are called
**unresolved at observation cutoff**, not dropped. FCFS is only a paired software
baseline; no paper workflow loss rate or observed hospital outcome is assumed.
Every replay report includes:

> Deterministic synthetic workload simulation used to test software ownership and queue logic. Not an observed outcome at Guru Nanak Hospital.

## Integration contract for Evans

- Parser calls: parse_request(text: str, today: date) -> dict | None and
  parse_request_regex(text: str, today: date) -> dict.
- Required extraction output: the seven scored fields; runtime language enum is
  en | sw | mixed. Additional expected metadata is reason_summary,
  urgency_hint, field_confidence, and missing_fields.
- Safety calls: danger.scan(text) -> "normal" | "check" | "urgent" and
  danger.combine(rule_level, urgency_hint) -> same.
- Run the exact same development records with
  python eval/run_eval.py --set messages --parser both --allow-unreviewed --out /tmp/mapokezi-eval-draft.md
  during integration. Remove --allow-unreviewed only after actual human review.
- Current scaffold blocks runtime scoring: the parser functions and danger functions
  are stubs; phone normalization is also unimplemented. The scorer reports these
  failures instead of dropping records. It does not implement or replace Evans's
  parser, danger, or queue components.
- Before handoff, add a queue test for a booked patient whose appointment is beyond
  booked_grace_minutes: document the fallback and prove the patient remains in a
  callable branch.
