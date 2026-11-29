"""Database tests (owner: Solomon). Run: pytest backend/tests -q

Covers the schema rules in README section 12, the views, the ORM models
staying in sync with schema.sql, the phone normaliser, init_db and backup.
All data here is fictional.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.exc import StatementError
from sqlalchemy.orm import Session

from backend.app import init_db
from backend.app import models as m
from backend.app.db import make_engine
from backend.app.phone import InvalidPhone, mask_phone, normalise_phone, try_normalise_phone

ROOT = Path(__file__).resolve().parents[2]
TS = "%Y-%m-%dT%H:%M:%S"


def ts(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime(TS)


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    init_db.create_database(path, sla_yaml=tmp_path / "missing.yaml")
    return path


@pytest.fixture
def conn(db_path: Path) -> Iterator[sqlite3.Connection]:
    c = sqlite3.connect(db_path)
    c.execute("PRAGMA foreign_keys = ON")
    yield c
    c.close()


@pytest.fixture
def engine(db_path: Path) -> Iterator[Engine]:
    eng = make_engine(f"sqlite:///{db_path}")
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as s:
        yield s


@pytest.fixture
def seeded(conn: sqlite3.Connection) -> sqlite3.Connection:
    """Minimal fictional world: 1 patient, 1 clinic + slot, 1 lane + counter, staff."""
    conn.executescript(
        """
        INSERT INTO staff(id, name, role, pin_hash) VALUES
          (1, 'Demo Reception', 'reception', 'x'), (2, 'Demo Counter', 'counter', 'x');
        INSERT INTO patient(id, full_name, phone, language) VALUES (1, 'Wanjiru Demo', '+254700000001', 'sw');
        INSERT INTO clinic(id, code, name) VALUES (1, 'DIAB', 'Diabetes clinic');
        INSERT INTO slot(id, clinic_id, doctor, start_at, end_at)
          VALUES (1, 1, 'Dr Demo', '2026-12-01T06:00:00', '2026-12-01T06:30:00');
        INSERT INTO queue_lane(id, code, prefix, name, clinic_id) VALUES (1, 'DIAB', 'D', 'Diabetes clinic', 1);
        INSERT INTO counter(id, lane_id, name) VALUES (1, 1, 'Room 3');
        """
    )
    return conn


# The queue views compute "today (Nairobi)" and ticket ages from SQLite's `'now'`,
# which is always the real wall clock. To make the time-sensitive view tests
# deterministic (otherwise they flake in the first ~25 min after Nairobi midnight,
# exactly when this hackathon runs), rebuild the views with `'now'` pinned to a
# fixed reference instant. The SQL under test is identical apart from that literal.
VIEWS_SQL = (ROOT / "database" / "views.sql").read_text(encoding="utf-8")
REF = "2026-06-15 09:00:00"  # fixed UTC reference (noon Nairobi — safely mid-day)
REF_DT = datetime(2026, 6, 15, 9, 0, 0, tzinfo=UTC)


def pin_views_to(c: sqlite3.Connection, ref: str = REF) -> None:
    """Recreate the three views with `'now'` replaced by a fixed timestamp `ref`."""
    for v in ("v_inbox", "v_queue_waiting", "v_queue_metrics"):
        c.execute(f"DROP VIEW IF EXISTS {v}")
    c.executescript(VIEWS_SQL.replace("'now'", f"'{ref}'"))


def confirm_request(c: sqlite3.Connection, slot_id: int = 1) -> int:
    cur = c.execute(
        "INSERT INTO booking_request(channel, patient_id, status, slot_id, confirmed_at) "
        "VALUES ('sms', 1, 'confirmed', ?, '2026-11-28T10:00:00')",
        (slot_id,),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


# ---------------------------------------------------------------------
# Schema rules (README section 12)
# ---------------------------------------------------------------------


def test_database_passes_health_check(db_path: Path) -> None:
    assert init_db.check_database(db_path) == []


def test_one_booking_per_slot(seeded: sqlite3.Connection) -> None:
    rid = confirm_request(seeded)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        confirm_request(seeded)
    # Slot stays taken after check-in, so nobody else can grab it.
    seeded.execute("UPDATE booking_request SET status = 'checked_in' WHERE id = ?", (rid,))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        confirm_request(seeded)


def test_slot_is_booked_follows_requests(seeded: sqlite3.Connection) -> None:
    def is_booked() -> int:
        return seeded.execute("SELECT is_booked FROM slot WHERE id = 1").fetchone()[0]

    seeded.execute("INSERT INTO booking_request(id, channel, raw_text) VALUES (10, 'sms', 'hi')")
    assert is_booked() == 0
    seeded.execute(
        "UPDATE booking_request SET status='confirmed', slot_id=1, patient_id=1, "
        "confirmed_at='2026-11-28T10:00:00' WHERE id = 10"
    )
    assert is_booked() == 1
    seeded.execute("INSERT INTO slot(id, clinic_id, start_at, end_at) VALUES (2, 1, '2026-12-01T07:00:00', '2026-12-01T07:30:00')")
    seeded.execute("UPDATE booking_request SET slot_id = 2 WHERE id = 10")  # rebooked
    assert is_booked() == 0
    assert seeded.execute("SELECT is_booked FROM slot WHERE id = 2").fetchone()[0] == 1


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO booking_request(channel, status, patient_id, confirmed_at) VALUES ('web','confirmed',1,'x')",
        "INSERT INTO booking_request(channel, status) VALUES ('web','declined')",
        "INSERT INTO booking_request(channel) VALUES ('fax')",
        "INSERT INTO booking_request(channel, priority) VALUES ('sms','high')",
        "INSERT INTO booking_request(channel, confidence) VALUES ('sms', 1.5)",
        "INSERT INTO booking_request(channel, parsed_json) VALUES ('sms', '{not json')",
        "INSERT INTO patient(full_name, phone) VALUES ('X', '0712345678')",
        "INSERT INTO patient(full_name, phone) VALUES ('X', '+254201234567')",
        "INSERT INTO patient(full_name, dob) VALUES ('X', '01/02/1990')",
        "INSERT INTO staff(name, role, pin_hash) VALUES ('X', 'doctor', 'x')",
        "INSERT INTO slot(clinic_id, start_at, end_at) VALUES (1, '2026-12-01T07:00:00', '2026-12-01T06:00:00')",
        "INSERT INTO slot(clinic_id, start_at, end_at) VALUES (99, '2026-12-01T06:00:00', '2026-12-01T07:00:00')",
        "INSERT INTO queue_lane(code, prefix, name) VALUES ('X', 'ab', 'X')",
        "INSERT INTO camp(name, held_on) VALUES ('X', 'next tuesday')",
    ],
)
def test_bad_rows_rejected(seeded: sqlite3.Connection, sql: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        seeded.execute(sql)


def test_ticket_number_unique_per_lane_per_nairobi_day(seeded: sqlite3.Connection) -> None:
    ins = "INSERT INTO queue_ticket(lane_id, number, display_code, kind, issued_at) VALUES (1, 7, 'D007', 'walk_in', ?)"
    seeded.execute(ins, ("2026-12-01T05:00:00",))  # 08:00 Nairobi
    with pytest.raises(sqlite3.IntegrityError, match="ux_ticket_lane_number_day"):
        seeded.execute(ins, ("2026-12-01T20:59:59",))  # 23:59 Nairobi, same day
    seeded.execute(ins, ("2026-12-01T21:00:00",))  # 00:00 Nairobi next day: allowed


@pytest.mark.parametrize(
    "sql",
    [
        # walk-in must not carry a booking; booked must
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, booking_request_id) VALUES (1, 1, 'D001', 'walk_in', 1)",
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind) VALUES (1, 1, 'D001', 'booked')",
        # called/serving/done need a counter and timestamps
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, status, called_at) VALUES (1, 1, 'D001', 'walk_in', 'called', 'x')",
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, status, counter_id) VALUES (1, 1, 'D001', 'walk_in', 'called', 1)",
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, status, counter_id, called_at) VALUES (1, 1, 'D001', 'walk_in', 'done', 1, 'x')",
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, priority) VALUES (1, 1, 'D001', 'walk_in', 'vip')",
    ],
)
def test_ticket_rules(seeded: sqlite3.Connection, sql: str) -> None:
    confirm_request(seeded)
    with pytest.raises(sqlite3.IntegrityError):
        seeded.execute(sql)


def test_booking_checked_in_once(seeded: sqlite3.Connection) -> None:
    rid = confirm_request(seeded)
    ins = "INSERT INTO queue_ticket(lane_id, number, display_code, kind, booking_request_id) VALUES (1, ?, ?, 'booked', ?)"
    seeded.execute(ins, (1, "D001", rid))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        seeded.execute(ins, (2, "D002", rid))


def test_audit_log_is_insert_only(seeded: sqlite3.Connection) -> None:
    seeded.execute(
        "INSERT INTO audit_log(staff_id, action, entity, entity_id, details) "
        "VALUES (1, 'confirm', 'booking_request', '1', '{\"after\": {\"status\": \"confirmed\"}}')"
    )
    with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
        seeded.execute("UPDATE audit_log SET action = 'tampered'")
    with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
        seeded.execute("DELETE FROM audit_log")


def test_transfer_rules(seeded: sqlite3.Connection) -> None:
    seeded.execute("INSERT INTO facility(id, registry_code, name, sign_public_key, box_public_key) VALUES (1, 'DEMO-1', 'Demo Hospital', 'pk', 'bk')")
    pkg = "11111111-2222-3333-4444-555555555555"
    ins = "INSERT INTO transfer(id, direction, facility_id, expires_at) VALUES (?, 'inbound', 1, '2099-01-01T00:00:00')"
    seeded.execute(ins, (pkg,))
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        seeded.execute(ins, (pkg,))  # same package can't arrive twice
    with pytest.raises(sqlite3.IntegrityError):  # outbound needs consent
        seeded.execute("INSERT INTO transfer(id, direction, facility_id, patient_id, expires_at) VALUES ('aaaaaaaa-2222-3333-4444-555555555555', 'outbound', 1, 1, '2099-01-01T00:00:00')")
    with pytest.raises(sqlite3.IntegrityError):  # only one facility can be this hospital
        seeded.executescript(
            "INSERT INTO facility(registry_code, name, sign_public_key, box_public_key, is_self) VALUES ('A','A','p','b',1);"
            "INSERT INTO facility(registry_code, name, sign_public_key, box_public_key, is_self) VALUES ('B','B','p','b',1);"
        )


def test_no_result_value_columns_anywhere(conn: sqlite3.Connection) -> None:
    banned = {"result", "result_value", "value_numeric", "result_text", "units", "reference_range"}
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in tables:
        if t == "app_setting":
            continue  # key/value settings, not results
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
        assert not cols & banned, f"{t} has result-like columns {cols & banned}"


# ---------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------


def test_v_inbox_sla_colour_and_order(seeded: sqlite3.Connection) -> None:
    now = datetime.now(UTC)
    rows = [
        (1, "normal", now - timedelta(minutes=10)),
        (2, "normal", now - timedelta(minutes=70)),
        (3, "normal", now - timedelta(minutes=130)),
        (4, "urgent", now - timedelta(minutes=1)),
    ]
    for rid, pri, created in rows:
        seeded.execute(
            "INSERT INTO booking_request(id, channel, priority, created_at) VALUES (?, 'sms', ?, ?)",
            (rid, pri, ts(created)),
        )
    confirm_request(seeded)  # confirmed: must not appear
    got = seeded.execute("SELECT id, sla_colour FROM v_inbox").fetchall()
    assert got == [(4, "green"), (3, "red"), (2, "amber"), (1, "green")]


def test_v_inbox_uses_config_thresholds(seeded: sqlite3.Connection) -> None:
    seeded.execute("UPDATE app_setting SET value = '5' WHERE key = 'sla_amber_minutes'")
    seeded.execute(
        "INSERT INTO booking_request(channel, created_at) VALUES ('sms', ?)",
        (ts(datetime.now(UTC) - timedelta(minutes=10)),),
    )
    assert seeded.execute("SELECT sla_colour FROM v_inbox").fetchone()[0] == "amber"


def test_v_queue_waiting_positions(seeded: sqlite3.Connection) -> None:
    pin_views_to(seeded)
    now = REF_DT
    for n, pri, mins in [(1, "normal", 30), (2, "normal", 20), (3, "urgent", 5), (4, "priority", 10)]:
        seeded.execute(
            "INSERT INTO queue_ticket(lane_id, number, display_code, kind, priority, issued_at) VALUES (1, ?, ?, 'walk_in', ?, ?)",
            (n, m.ticket_display_code("D", n), pri, ts(now - timedelta(minutes=mins))),
        )
    got = seeded.execute("SELECT display_code, position FROM v_queue_waiting ORDER BY position").fetchall()
    assert got == [("D003", 1), ("D004", 2), ("D001", 3), ("D002", 4)]


def test_v_queue_metrics(seeded: sqlite3.Connection) -> None:
    pin_views_to(seeded)
    now = REF_DT
    # Two finished tickets: waits 10 and 20 min, services 4 and 6 min. One waiting.
    for n, wait, svc in [(1, 10, 4), (2, 20, 6)]:
        issued = now - timedelta(minutes=50)
        called = issued + timedelta(minutes=wait)
        done = called + timedelta(minutes=svc)
        seeded.execute(
            "INSERT INTO queue_ticket(lane_id, number, display_code, kind, status, counter_id, issued_at, called_at, served_at, done_at) "
            "VALUES (1, ?, ?, 'walk_in', 'done', 1, ?, ?, ?, ?)",
            (n, f"D00{n}", ts(issued), ts(called), ts(called), ts(done)),
        )
    # 15m30s so the view's CAST(... AS INTEGER) floors cleanly to 15 (an exact
    # 15.000 min gap can underflow to 14 in float julianday arithmetic).
    seeded.execute(
        "INSERT INTO queue_ticket(lane_id, number, display_code, kind, issued_at) VALUES (1, 3, 'D003', 'walk_in', ?)",
        (ts(now - timedelta(minutes=15, seconds=30)),),
    )
    row = seeded.execute(
        "SELECT waiting, served, open_counters, median_wait_minutes, median_service_minutes, "
        "longest_wait_minutes, served_last_hour FROM v_queue_metrics WHERE lane_code = 'DIAB'"
    ).fetchone()
    assert row == (1, 2, 1, 15.0, 5.0, 15, 2)


# ---------------------------------------------------------------------
# ORM models match schema.sql
# ---------------------------------------------------------------------


def test_models_match_schema(conn: sqlite3.Connection) -> None:
    db_tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    orm_tables = set(m.Base.metadata.tables)
    assert orm_tables == db_tables, f"only in ORM: {orm_tables - db_tables}; only in SQL: {db_tables - orm_tables}"

    for name, table in m.Base.metadata.tables.items():
        info = {r[1]: r for r in conn.execute(f"PRAGMA table_info({name})")}
        assert set(table.columns.keys()) == set(info), f"{name}: columns differ"
        for col in table.columns:
            _cid, _n, _type, notnull, _default, pk = info[col.name]
            assert bool(pk) == col.primary_key, f"{name}.{col.name}: primary key differs"
            if not col.primary_key:
                assert bool(notnull) == (not col.nullable), f"{name}.{col.name}: NOT NULL differs"
        db_fks = {(r[3], r[2], r[4]) for r in conn.execute(f"PRAGMA foreign_key_list({name})")}
        orm_fks = {(fk.parent.name, fk.column.table.name, fk.column.name) for fk in table.foreign_keys}
        assert orm_fks == db_fks, f"{name}: foreign keys differ"


def test_orm_round_trip_and_rules(session: Session) -> None:
    staff = m.Staff(name="Demo Reception", role=m.StaffRole.RECEPTION, pin_hash="x")
    patient = m.Patient(full_name="Wanjiru Demo", phone=normalise_phone("0700 000 001"), language=m.Language.SW)
    clinic = m.Clinic(code="DIAB", name="Diabetes clinic")
    start = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)
    slot = m.Slot(clinic=clinic, doctor="Dr Demo", start_at=start, end_at=start + timedelta(minutes=30))
    req = m.BookingRequest(channel=m.Channel.SMS, raw_text="Habari", parsed_json={"clinic": "DIAB"}, patient=patient)
    session.add_all([staff, patient, clinic, slot, req])
    session.commit()

    req.status = m.RequestStatus.CONFIRMED
    req.slot = slot
    req.confirmed_at = m.utcnow()
    session.commit()
    session.refresh(slot)
    assert slot.is_booked is True  # set by the DB trigger
    assert slot.start_at == start and slot.start_at.tzinfo is UTC
    raw = session.connection().exec_driver_sql("SELECT start_at FROM slot").scalar()
    assert raw == "2026-12-01T06:00:00"

    entry = m.AuditLog(staff_id=staff.id, action="confirm", entity="booking_request", entity_id=str(req.id), details={"after": {"status": "confirmed"}})
    session.add(entry)
    session.commit()
    entry.action = "tampered"
    with pytest.raises(m.AuditLogIsInsertOnly):
        session.commit()
    session.rollback()
    session.delete(session.get(m.AuditLog, entry.id))
    with pytest.raises(m.AuditLogIsInsertOnly):
        session.commit()
    session.rollback()

    with pytest.raises(StatementError, match="naive"):
        session.add(m.Slot(clinic=clinic, start_at=datetime(2026, 12, 2, 9, 0), end_at=datetime(2026, 12, 2, 9, 30)))
        session.commit()
    session.rollback()
    assert repr(patient) == f"Patient(id={patient.id})"  # no PII in logs
    assert session.scalars(select(m.BookingRequest)).one().status is m.RequestStatus.CONFIRMED


def test_foreign_keys_enforced_on_engine_connections(session: Session) -> None:
    assert session.connection().exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


# ---------------------------------------------------------------------
# Phone normaliser
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    ["0712345678", "0712 345 678", "712345678", "254712345678", "+254712345678",
     "+254 712-345-678", "+254 (0)712 345 678", "00254712345678", " +254712345678 "],
)  # fmt: skip
def test_phone_normalises(raw: str) -> None:
    assert normalise_phone(raw) == "+254712345678"


def test_phone_safaricom_01_range() -> None:
    assert normalise_phone("0110 123 456") == "+254110123456"


@pytest.mark.parametrize("raw", ["", "abc", "0712", "07123456789", "+255712345678", "020 1234567", "+254812345678"])
def test_phone_rejects(raw: str) -> None:
    with pytest.raises(InvalidPhone):
        normalise_phone(raw)
    assert try_normalise_phone(raw) is None


def test_phone_mask() -> None:
    assert mask_phone("+254712345678") == "+254712***678"


# ---------------------------------------------------------------------
# init_db and backup
# ---------------------------------------------------------------------


def test_init_db_refuses_existing(db_path: Path) -> None:
    with pytest.raises(init_db.InitDbError, match="already exists"):
        init_db.create_database(db_path)


def test_init_db_file_is_owner_only(db_path: Path) -> None:
    assert (db_path.stat().st_mode & 0o077) == 0


def test_init_db_reset_needs_demo_mode(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("DEMO_MODE", "false")
    assert init_db.main(["--reset"]) == 2
    assert db_path.exists()
    monkeypatch.setenv("DEMO_MODE", "true")
    assert init_db.main(["--reset"]) == 0
    assert init_db.main(["--check"]) == 0


def test_init_db_reads_sla_yaml(tmp_path: Path) -> None:
    cfg = tmp_path / "sla.yaml"
    cfg.write_text("inbox:\n  amber_minutes: 30\n  red_minutes: 90\n")
    path = tmp_path / "x.db"
    init_db.create_database(path, sla_yaml=cfg)
    with sqlite3.connect(path) as c:
        assert dict(c.execute("SELECT key, value FROM app_setting")) == {"sla_amber_minutes": "30", "sla_red_minutes": "90"}
    bad = tmp_path / "bad.yaml"
    bad.write_text("amber_minutes: 120\nred_minutes: 60\n")
    with pytest.raises(init_db.InitDbError):
        init_db.load_sla_settings(bad)


def test_backup_script(db_path: Path, tmp_path: Path) -> None:
    out = tmp_path / "backups"
    env = {**os.environ, "DB_PATH": str(db_path), "BACKUP_DIR": str(out), "KEEP": "1"}
    script = ROOT / "scripts" / "backup.sh"
    subprocess.run([str(script)], env=env, check=True, capture_output=True)
    files = list(out.glob("mapokezi-*.db"))
    assert len(files) == 1
    assert (out.stat().st_mode & 0o777) == 0o700
    assert (files[0].stat().st_mode & 0o777) == 0o600
    assert init_db.check_database(files[0]) == []
    bad = subprocess.run([str(script)], env={**env, "KEEP": "0"}, capture_output=True)
    assert bad.returncode == 2
