# Mapokezi - instructions for Claude Code

Front-desk booking inbox and check-in queue for a Nairobi hospital (hackathon, Track 2).
Read README sections 6, 12, 13 and 20 before changing code. Keep changes small.

## Non-negotiable rules
- Fictional data only. Never add real names, phone numbers or patient data.
- Staff decide: never write code that books, calls a ticket, escalates, transfers or sends
  SMS without a staff action.
- Never store or show test result values.
- Every create, update, confirm, call, escalate and transfer writes an audit entry.
- Claude receives message text only, never database records.
- Claude unreachable means manual entry. The core must work without internet.
- Display board shows ticket codes only, never names.

## Conventions
- Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2, type hints everywhere.
- Phone numbers in E.164 (+2547XXXXXXXX).
- API base path /api/v1. Match README section 13 exactly.
- Frontend: React + TypeScript + Tailwind; components in src/components, pages in src/pages.
- Thresholds live in config/*.yaml, never hard-coded.
- Prefer the standard library and existing code over new dependencies.
- Branch per task (db/, data/, feat/, deploy/, api/, ui/). PR to main. Evans merges.

## Scaffold state
- This repo starts as a thin skeleton. Look for `TODO(<owner>)` markers; each maps to a
  GitHub issue. Owners: solomon (db), abdi (data/eval), evans (engines/deploy),
  pearl (frontend), phidel (backend).
- Routers currently return mock data shaped like README section 13. Replace mocks with
  real DB queries; keep the response shapes in backend/app/schemas.py and
  frontend/src/api/types.ts in sync.

## Database (Solomon)
- `database/schema.sql` is the source of truth; `backend/app/models.py` mirrors it.
  Change both in the same PR; `backend/tests/test_database.py` fails if they drift.
- Build the DB with `python -m backend.app.init_db` (never `Base.metadata.create_all`).
- Timestamps: aware UTC datetimes. "Today" is the Nairobi day: `date(ts, '+3 hours')`.
- Normalise phones with `backend.app.phone.normalise_phone` before writing.
- `audit_log` is insert-only. `slot.is_booked` is set by DB triggers: read it, don't write it.
