from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime

import pytest
from passlib.context import CryptContext
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app import models
from database.seed.generate_fixtures import seed_database


PINS = {"reception": "1111", "counter": "2222", "nurse": "3333",
        "lab": "4444", "admin": "5555"}


def _url(path):
    return f"sqlite:///{path}"


def _snapshot(engine, *, include_pin_hashes=False):
    with Session(engine) as session:
        result = {}
        for model in (models.Patient, models.Clinic, models.QueueLane, models.Counter,
                      models.Slot, models.BookingRequest, models.QueueTicket, models.Staff):
            rows = session.scalars(select(model).order_by(model.id)).all()
            result[model.__tablename__] = []
            for obj in rows:
                record = {column.name: getattr(obj, column.name)
                          for column in model.__table__.columns}
                if not include_pin_hashes and model is models.Staff:
                    record.pop("pin_hash")
                for key, value in record.items():
                    if isinstance(value, (date, datetime)):
                        record[key] = value.isoformat()
                result[model.__tablename__].append(record)
        return result


def test_core_seed_invariants_and_wanjiru_story(tmp_path):
    path = tmp_path / "demo.db"
    manifest, printed_path = seed_database(_url(path), 42, reset=False)
    assert printed_path == str(path.resolve())
    assert manifest["patients"] == 300
    assert manifest["clinics"] == manifest["lanes"] == 4
    assert manifest["counters"] == 6
    assert manifest["slots"] == 360

    engine = create_engine(_url(path))
    with Session(engine) as session:
        patients = session.scalars(select(models.Patient)).all()
        assert len(patients) == 300
        assert len({patient.phone for patient in patients}) == 300
        assert all(patient.phone.startswith(("+2547", "+2541")) for patient in patients)
        assert all(patient.dob is None or patient.dob <= date(2026, 11, 29) for patient in patients)
        assert {patient.language for patient in patients} == {"en", "sw"}
        assert session.query(models.Clinic).count() == 4
        assert session.query(models.QueueLane).count() == 4
        assert session.query(models.Counter).count() == 6
        assert session.query(models.Slot).count() == 360
        assert len({slot.start_at.date() for slot in session.scalars(select(models.Slot)).all()}) == 10
        assert Counter(staff.role for staff in session.scalars(select(models.Staff)).all()) == {
            "reception": 1, "counter": 1, "nurse": 1, "lab": 1, "admin": 1,
        }
        ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
        for staff in session.scalars(select(models.Staff)).all():
            assert staff.pin_hash.startswith("$2")
            assert staff.pin_hash not in PINS.values()
            assert ctx.verify(PINS[staff.role], staff.pin_hash)

        request = session.get(models.BookingRequest, 1)
        assert request.status == "drafted"
        assert request.raw_text == (
            "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, "
            "ni Wanjiru 0712 345 678"
        )
        assert request.parsed_json["patient_name"] == "Wanjiru"
        assert request.parsed_json["phone"] == "+254712345678"
        assert request.parsed_json["language"] == "sw"
        assert request.parsed_json["service"] == "DIAB"
        assert request.parsed_json["preferred_date"] == "2026-12-01"
        assert request.parsed_json["preferred_time_window"] == "morning"
        assert request.parsed_json["is_returning_patient"] is None
        assert request.parsed_json["reason_summary"] == "Wants a diabetes clinic appointment"
        assert request.parsed_json["urgency_hint"] == "none"
        assert "is_returning_patient" in request.parsed_json["missing_fields"]
        slot = session.scalar(select(models.Slot).join(models.Clinic).where(
            models.Clinic.code == "DIAB", models.Slot.start_at == datetime(2026, 12, 1, 6, 0, tzinfo=UTC)))
        assert slot is not None and slot.is_booked is False
        assert session.get(models.BookingRequest, 2).priority == "urgent"
        assert session.get(models.BookingRequest, 3).priority == "check"
        tickets = session.scalars(select(models.QueueTicket).order_by(models.QueueTicket.number)).all()
        assert [ticket.display_code for ticket in tickets] == [f"D{i:03d}" for i in range(1, 7)]
        assert all(ticket.issued_at.date() == date(2026, 12, 1) for ticket in tickets)
        assert not session.scalar(select(models.QueueTicket).where(models.QueueTicket.display_code == "D007"))
    engine.dispose()


def test_seed_is_reproducible_and_reset_rejects_mutated_database(tmp_path):
    path = tmp_path / "demo.db"
    url = _url(path)
    seed_database(url, 42, reset=False)
    engine = create_engine(url)
    before = _snapshot(engine)
    engine.dispose()
    seed_database(url, 42, reset=True)
    engine = create_engine(url)
    after = _snapshot(engine)
    assert before == after
    with Session(engine) as session:
        assert session.query(models.AuditLog).count() == 2
        assert all(log.staff_id is None for log in session.scalars(select(models.AuditLog)).all())
        request = session.get(models.BookingRequest, 1)
        request.slot_id = session.query(models.Slot.id).first()[0]
        request.confirmed_at = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)
        request.status = "confirmed"
        session.commit()
    engine.dispose()
    with pytest.raises(ValueError, match="contents changed"):
        seed_database(url, 42, reset=True)


def test_different_seed_changes_randomized_records_only(tmp_path):
    path = tmp_path / "demo.db"
    url = _url(path)
    seed_database(url, 42, reset=False)
    engine = create_engine(url)
    before = _snapshot(engine)
    engine.dispose()
    seed_database(url, 43, reset=True)
    engine = create_engine(url)
    after = _snapshot(engine)
    assert before["patient"] != after["patient"]
    for table in ("clinic", "queue_lane", "counter", "queue_ticket"):
        assert before[table] == after[table]
    assert before["booking_request"] == after["booking_request"]
    assert before["slot"] != after["slot"]
    assert all(not row["is_booked"] for row in after["slot"])
    engine.dispose()


def test_reset_preserves_append_only_audit_markers(tmp_path):
    path = tmp_path / "demo.db"
    url = _url(path)
    seed_database(url, 42, reset=False)
    engine = create_engine(url)
    with engine.connect() as connection:
        triggers = set(connection.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='audit_log'"
        ).scalars())
        assert {"audit_no_update", "audit_no_delete"} <= triggers
    engine.dispose()
    seed_database(url, 42, reset=True)
    engine = create_engine(url)
    with Session(engine) as session:
        assert session.query(models.Patient).count() == 300
        assert session.query(models.AuditLog).count() == 2
    engine.dispose()


def test_reset_is_refused_for_non_demo_settings_even_on_empty_db(tmp_path):
    with pytest.raises(ValueError, match="DEMO_MODE is false"):
        seed_database(_url(tmp_path / "non-demo.db"), 42, reset=True, demo_mode=False)
