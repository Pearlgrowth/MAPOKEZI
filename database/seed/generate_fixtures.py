"""Create deterministic, fictional core demo data in the configured SQLite DB.

Run from the repository root with ``python database/seed/generate_fixtures.py --seed 42``.
Reset is restricted to SQLite demo databases and refuses to erase data that was
not produced by this generator (or whose generated baseline has since changed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, inspect, select
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.config import get_settings

DEMO_TODAY = get_settings().demo_date
DEMO_REQUEST_DATE = date(2026, 11, 29)
WEEK_START = DEMO_TODAY  # Demo clock anchors Tuesday 1 December 2026.
GENERATOR_VERSION = "core-v1"
MODEL_NAMES = (
    "Kikuyu", "Luo", "Luhya", "Kamba", "Kalenjin", "Somali",
    "Punjabi Sikh", "Coastal Kenyan",
)
GIVEN_NAMES = (
    ("Wanjiru", "Wambui", "Nyambura", "Gathoni", "Kariuki"),
    ("Achieng", "Otieno", "Atieno", "Omondi", "Odhiambo"),
    ("Wekesa", "Naliaka", "Nasimiyu", "Barasa", "Wafula"),
    ("Mutua", "Nduku", "Muthoki", "Kioko", "Kavindu"),
    ("Chebet", "Kiptoo", "Jepchirchir", "Kipchoge", "Kiplagat"),
    ("Amina", "Hassan", "Yusuf", "Abdi", "Halima"),
    ("Simran", "Harpreet", "Gurpreet", "Jaspreet", "Amrit"),
    ("Asha", "Zawadi", "Mwanaidi", "Salim", "Bakari"),
)
FAMILY_NAMES = (
    ("Njeri", "Kihara", "Maina", "Waweru", "Muriuki"),
    ("Ochieng", "Odhiambo", "Onyango", "Awuor", "Okello"),
    ("Wanyonyi", "Wafula", "Wekesa", "Barasa", "Nakhumicha"),
    ("Mutiso", "Musyoka", "Muli", "Kilonzo", "Nzioki"),
    ("Kiptoo", "Kipchumba", "Chepkoech", "Koech", "Kimutai"),
    ("Farah", "Aden", "Mohamed", "Ismail", "Abdullahi"),
    ("Singh", "Kaur", "Bains", "Dhillon", "Sandhu"),
    ("Mwakio", "Mbarak", "Juma", "Mashauri", "Chao"),
)
DOCTORS = (
    "Dr Amina Njeri", "Dr Peter Ochieng", "Dr Lillian Wekesa",
    "Dr David Mutiso", "Dr Ruth Chebet", "Dr Yusuf Farah",
    "Dr Harjit Kaur", "Dr Zawadi Mwakio",
)
STAFF = (
    (1, "Demo Reception", "reception", "1111"),
    (2, "Demo Counter", "counter", "2222"),
    (3, "Demo Nurse", "nurse", "3333"),
    (4, "Demo Lab", "lab", "4444"),
    (5, "Demo Admin", "admin", "5555"),
)
DEMO_PIN_ROLES = {"1111": "reception", "2222": "counter", "3333": "nurse",
                  "4444": "lab", "5555": "admin"}


def _model_rows_for_fingerprint(session: Session) -> list[dict[str, Any]]:
    from backend.app import models

    result: list[dict[str, Any]] = []
    for model in (models.Staff, models.Patient, models.Clinic, models.Slot,
                  models.BookingRequest, models.QueueLane, models.Counter,
                  models.QueueTicket, models.AuditLog):
        pk = model.__table__.primary_key.columns.values()[0]
        for obj in session.scalars(select(model).order_by(pk)):
            if (model is models.AuditLog and obj.action == "fixture_seed"
                    and obj.entity == GENERATOR_VERSION):
                continue
            row: dict[str, Any] = {column.name: getattr(obj, column.name)
                                   for column in model.__table__.columns}
            for key, value in row.items():
                if isinstance(value, (date, datetime)):
                    row[key] = value.isoformat()
            result.append({"table": model.__tablename__, "row": row})
    return result


def _fingerprint(session: Session) -> str:
    content = json.dumps(_model_rows_for_fingerprint(session), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _settings_database_url(database_url: str | None) -> tuple[str, bool]:
    from backend.app.config import get_settings

    settings = get_settings()
    return database_url or settings.database_url, settings.demo_mode


def _make_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        raise ValueError("Fixture generation is restricted to SQLite demo databases.")
    engine = create_engine(database_url, connect_args={"check_same_thread": False})
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def _database_path(engine: Engine) -> str:
    database = engine.url.database
    if database in (None, ":memory:"):
        return database or ":memory:"
    return str(Path(database).expanduser().resolve())


def _is_empty(engine: Engine) -> bool:
    inspector = inspect(engine)
    with engine.connect() as connection:
        for table_name in inspector.get_table_names():
            if table_name.startswith("sqlite_") or table_name == "app_setting":
                continue
            if connection.exec_driver_sql(
                f'SELECT COUNT(*) FROM "{table_name}"'
            ).scalar_one():
                return False
    return True


def _clinic_local(day: date, at: time) -> datetime:
    return datetime.combine(day, at).replace(tzinfo=ZoneInfo("Africa/Nairobi")).astimezone(UTC)


def _reset_guard(session: Session, demo_mode: bool) -> None:
    from backend.app import models

    if not demo_mode:
        raise ValueError("Refusing --reset because DEMO_MODE is false.")
    markers = session.scalars(select(models.AuditLog).where(
        models.AuditLog.action == "fixture_seed",
        models.AuditLog.entity == GENERATOR_VERSION,
    ).order_by(models.AuditLog.id.desc())).all()
    if not markers:
        raise ValueError("Refusing --reset: this database has no fixture-generator marker.")
    audit_rows = session.scalars(select(models.AuditLog)).all()
    if len(audit_rows) != len(markers):
        raise ValueError("Refusing --reset: database contains audit history beyond fixture markers.")
    fixture_tables = {models.Staff.__tablename__, models.Patient.__tablename__,
                       models.Clinic.__tablename__, models.Slot.__tablename__,
                       models.BookingRequest.__tablename__, models.QueueLane.__tablename__,
                       models.Counter.__tablename__, models.QueueTicket.__tablename__,
                       models.AuditLog.__tablename__, "app_setting"}
    bind = session.get_bind()
    for table_name in inspect(bind).get_table_names():
        if table_name.startswith("sqlite_") or table_name in fixture_tables:
            continue
        count = session.connection().exec_driver_sql(
            f'SELECT COUNT(*) FROM "{table_name}"').scalar_one()
        if count:
            raise ValueError(f"Refusing --reset: non-fixture table {table_name} contains data.")
    marker = markers[0]
    expected = (marker.details or {}).get("baseline_sha256")
    actual = _fingerprint(session)
    if not expected or expected != actual:
        raise ValueError(
            "Refusing --reset: database contents changed since fixture generation. "
            "Use a fresh demo database path instead."
        )


def _clear_fixture_rows(session: Session) -> None:
    from backend.app import models

    for model in (models.QueueTicket, models.BookingRequest, models.Counter,
                  models.Slot, models.QueueLane, models.Clinic, models.Patient,
                  models.Staff):
        session.query(model).delete(synchronize_session=False)


def _phone_numbers(rng: random.Random, total: int) -> list[str]:
    result = ["+254712345678"]  # Synthetic demo contact; SMS must remain disabled/sandboxed.
    seen = set(result)
    while len(result) < total:
        prefix = rng.choice(("7", "1"))
        number = f"+254{prefix}{rng.randrange(0, 100_000_000):08d}"
        if number not in seen:
            seen.add(number)
            result.append(number)
    return result


def _clinic_lanes() -> list[dict[str, str]]:
    import yaml

    rules = yaml.safe_load((ROOT / "config" / "queue.yaml").read_text(encoding="utf-8"))
    lanes = rules.get("lanes", [])
    required = {"GOPD", "DIAB", "HTN", "ANC"}
    if {item.get("code") for item in lanes} != required:
        raise ValueError("config/queue.yaml must define exactly GOPD, DIAB, HTN and ANC lanes.")
    return lanes


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    current = start
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return days


def _patient_data(rng: random.Random, phone: str, index: int) -> dict[str, Any]:
    if index == 0:
        return {"full_name": "Wanjiru Njeri", "phone": phone,
                "dob": date(1991, 4, 12), "language": "sw"}
    community = (index - 1) % len(MODEL_NAMES)
    name_i = (index - 1) // len(MODEL_NAMES) + 1
    given = GIVEN_NAMES[community][name_i % len(GIVEN_NAMES[community])]
    surname = FAMILY_NAMES[community][(name_i // len(GIVEN_NAMES[community])) % len(FAMILY_NAMES[community])]
    # Repeat community combinations with a fictional middle initial to keep names unique.
    cycle = name_i // (len(GIVEN_NAMES[community]) * len(FAMILY_NAMES[community]))
    full_name = f"{given} {surname}" if cycle == 0 else f"{given} {surname} {chr(65 + cycle)}"
    age = rng.randint(6, 90)
    days_old = age * 365 + rng.randrange(0, 365)
    dob = DEMO_TODAY - timedelta(days=days_old)
    return {"full_name": full_name, "phone": phone, "dob": dob,
            "language": rng.choice(("en", "sw"))}


def _booking_parsed(name: str | None, phone: str | None, language: str, service: str,
                    reason: str, *, returning: bool | None = None,
                    preferred_date: str | None = None,
                    preferred_time: str | None = None,
                    urgency_hint: str = "none") -> dict[str, Any]:
    fields = {"patient_name": name, "phone": phone, "language": language,
              "service": service, "preferred_date": preferred_date,
              "preferred_time_window": preferred_time,
              "is_returning_patient": returning}
    confidences = {key: 0.0 if value is None else 0.9 for key, value in fields.items()}
    return {**fields, "reason_summary": reason, "urgency_hint": urgency_hint,
            "field_confidence": confidences,
            "missing_fields": [key for key, value in fields.items() if value is None]}


def _build_seed(session: Session, seed: int) -> dict[str, int]:
    from passlib.context import CryptContext

    from backend.app import models

    rng = random.Random(seed)
    lanes_cfg = _clinic_lanes()
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

    for staff_id, name, role, pin in STAFF:
        session.add(models.Staff(id=staff_id, name=name, role=role,
                                 pin_hash=pwd_context.hash(pin),
                                 created_at=_clinic_local(DEMO_REQUEST_DATE, time(7, 0))))
    clinics_by_code: dict[str, models.Clinic] = {}
    lanes_by_code: dict[str, models.QueueLane] = {}
    for index, item in enumerate(lanes_cfg, start=1):
        clinic = models.Clinic(id=index, code=item["code"], name=item["name"])
        lane = models.QueueLane(id=index, code=item["code"], prefix=item["prefix"],
                                name=item["name"], clinic_id=clinic.id)
        session.add_all((clinic, lane))
        clinics_by_code[item["code"]] = clinic
        lanes_by_code[item["code"]] = lane
    session.flush()

    counters = (("GOPD", "Room A1"), ("GOPD", "Room A2"),
                ("DIAB", "Room D1"), ("DIAB", "Room D2"),
                ("HTN", "Room H1"), ("ANC", "Room M1"))
    for counter_id, (lane_code, name) in enumerate(counters, start=1):
        session.add(models.Counter(id=counter_id, lane_id=lanes_by_code[lane_code].id,
                                   name=name, is_open=True))

    for patient_id, phone in enumerate(_phone_numbers(rng, 300), start=1):
        session.add(models.Patient(id=patient_id, **_patient_data(rng, phone, patient_id - 1),
                                   created_at=_clinic_local(DEMO_REQUEST_DATE, time(7, 0))))
    session.flush()

    days = _weekdays(WEEK_START, 10)
    slot_id = 1
    wanjiru_slot_id: int | None = None
    for day in days:
        for clinic_index, clinic_code in enumerate(("GOPD", "DIAB", "HTN", "ANC")):
            doctor = DOCTORS[(clinic_index + rng.randrange(len(DOCTORS))) % len(DOCTORS)]
            for slot_number in range(9):
                starts = datetime.combine(day, time(9, 0)) + timedelta(minutes=20 * slot_number)
                session.add(models.Slot(
                    id=slot_id, clinic_id=clinics_by_code[clinic_code].id,
                    doctor=doctor, start_at=_clinic_local(day, starts.time()),
                    end_at=_clinic_local(day, (starts + timedelta(minutes=20)).time()),
                ))
                if clinic_code == "DIAB" and day == DEMO_TODAY and starts.time() == time(9, 0):
                    wanjiru_slot_id = slot_id
                slot_id += 1

    wanjiru = session.get(models.Patient, 1)
    wanjiru_text = (
        "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, "
        "ni Wanjiru 0712 345 678"
    )
    wanjiru_parsed = _booking_parsed(
        "Wanjiru", "+254712345678", "sw", "DIAB",
        "Wants a diabetes clinic appointment", preferred_date="2026-12-01",
        preferred_time="morning",
    )
    wanjiru_parsed["field_confidence"].update({
        "patient_name": 0.82, "phone": 0.99, "language": 0.98,
        "service": 0.96, "preferred_date": 0.90,
        "preferred_time_window": 0.93,
    })
    wanjiru_parsed["missing_fields"] = ["surname", "is_returning_patient"]
    session.add(models.BookingRequest(
        id=1, patient_id=wanjiru.id, channel="simulated", raw_text=wanjiru_text,
        parsed_json=wanjiru_parsed, confidence=0.92, priority="normal", status="drafted",
        owner_staff_id=1, slot_id=None,
        created_at=_clinic_local(DEMO_REQUEST_DATE, time(8, 0)),
        updated_at=_clinic_local(DEMO_REQUEST_DATE, time(8, 0)), confirmed_at=None,
    ))

    urgent_text = "Nina maumivu ya kifua sasa, naomba msaada kutoka reception."
    session.add(models.BookingRequest(
        id=2, patient_id=2, channel="simulated", raw_text=urgent_text,
        parsed_json=_booking_parsed(None, None, "sw", "GOPD",
                                    "Reports chest pain; staff review requested",
                                    urgency_hint="possible"),
        confidence=0.61, priority="urgent", status="urgent", owner_staff_id=None,
        slot_id=None, created_at=_clinic_local(DEMO_TODAY, time(5, 0)),
        updated_at=_clinic_local(DEMO_TODAY, time(5, 0)),
        confirmed_at=None,
    ))
    check_text = "No bleeding now, but I want to ask about an antenatal appointment."
    session.add(models.BookingRequest(
        id=3, patient_id=3, channel="simulated", raw_text=check_text,
        parsed_json=_booking_parsed(None, None, "en", "ANC",
                                    "Asks about an antenatal appointment",
                                    urgency_hint="none"),
        confidence=0.74, priority="check", status="new", owner_staff_id=None,
        slot_id=None, created_at=_clinic_local(DEMO_TODAY, time(7, 10)),
        updated_at=_clinic_local(DEMO_TODAY, time(7, 10)),
        confirmed_at=None,
    ))

    session.flush()
    for number in range(1, 7):
        issued_at = _clinic_local(DEMO_TODAY, time(8, 4)) + timedelta(minutes=number)
        session.add(models.QueueTicket(
            id=number, lane_id=lanes_by_code["DIAB"].id, number=number,
            display_code=f"D{number:03d}", patient_id=number + 3,
            booking_request_id=None, kind="walk_in", priority="normal", status="done",
            counter_id=3 if number % 2 else 4, recall_count=0, issued_at=issued_at,
            called_at=issued_at + timedelta(minutes=1),
            served_at=issued_at + timedelta(minutes=2),
            done_at=issued_at + timedelta(minutes=8),
        ))
    session.flush()
    if wanjiru_slot_id is None:
        raise RuntimeError("Required Wanjiru DIAB slot was not created.")
    return {"patients": 300, "staff": 5, "clinics": 4, "lanes": 4,
            "counters": 6, "slots": slot_id - 1, "booking_requests": 3,
            "queue_tickets": 6, "wanjiru_slot_id": wanjiru_slot_id}


def seed_database(database_url: str, seed: int, reset: bool,
                  demo_mode: bool = True) -> tuple[dict[str, int], str]:
    from backend.app import models  # noqa: F401 - register ORM tables
    from backend.app.init_db import create_database, check_database
    from backend.app import models

    engine = _make_engine(database_url)
    path = _database_path(engine)
    if reset and not demo_mode:
        raise ValueError("Refusing --reset because DEMO_MODE is false.")
    if not Path(path).exists() or Path(path).stat().st_size == 0:
        create_database(Path(path))
    problems = check_database(Path(path))
    if problems:
        raise ValueError("Database schema/health check failed: " + "; ".join(problems))
    try:
        with Session(engine, expire_on_commit=False) as session:
            has_rows = not _is_empty(engine)
            if has_rows and not reset:
                raise ValueError("Database is not empty; pass --reset for a verified demo reset.")
            if has_rows:
                from backend.app.models import Base
                table_names = set(inspect(engine).get_table_names())
                model_tables = set(Base.metadata.tables)
                unexpected_tables = {name for name in table_names
                                     if not name.startswith("sqlite_")} - model_tables
                if unexpected_tables:
                    raise ValueError(
                        "Refusing --reset: database contains tables outside the core fixture schema: "
                        + ", ".join(sorted(unexpected_tables))
                    )
                _reset_guard(session, demo_mode)
                _clear_fixture_rows(session)
                session.flush()
            manifest = _build_seed(session, seed)
            baseline_hash = _fingerprint(session)
            next_audit_id = (session.query(models.AuditLog.id)
                             .order_by(models.AuditLog.id.desc()).first())
            marker_id = (next_audit_id[0] if next_audit_id else 0) + 1
            session.add(models.AuditLog(
                id=marker_id, staff_id=None, action="fixture_seed", entity=GENERATOR_VERSION,
                entity_id=str(seed), details={"seed": seed, "baseline_sha256": baseline_hash},
                at=_clinic_local(DEMO_REQUEST_DATE, time(7, 0)),
            ))
            session.flush()
            manifest["audit_log"] = 1
            _validate_seed(session, manifest)
            session.commit()
    except Exception:
        engine.dispose()
        raise
    engine.dispose()
    return manifest, path


def _validate_seed(session: Session, manifest: dict[str, int]) -> None:
    from passlib.context import CryptContext

    from backend.app import models

    if session.query(models.Patient).count() != 300:
        raise RuntimeError("Fixture validation failed: expected exactly 300 patients.")
    phones = [row[0] for row in session.query(models.Patient.phone).all()]
    if len(set(phones)) != 300 or any(
        re.fullmatch(r"\+254[17]\d{8}", phone) is None for phone in phones
    ):
        raise RuntimeError("Fixture validation failed: patient phones are not unique E.164 Kenya mobiles.")
    if any(patient.dob is not None and patient.dob > DEMO_TODAY
           for patient in session.scalars(select(models.Patient)).all()):
        raise RuntimeError("Fixture validation failed: a patient DOB is in the future.")
    if session.query(models.Clinic).count() != 4 or session.query(models.QueueLane).count() != 4:
        raise RuntimeError("Fixture validation failed: expected four clinics and queue lanes.")
    if session.query(models.Counter).count() != 6:
        raise RuntimeError("Fixture validation failed: expected six counters.")
    role_counts = Counter(row[0] for row in session.query(models.Staff.role).all())
    if set(role_counts) != {"reception", "counter", "nurse", "lab", "admin"}:
        raise RuntimeError("Fixture validation failed: missing a staff role.")
    ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
    by_role = {staff.role: staff for staff in session.query(models.Staff).all()}
    for pin, role in DEMO_PIN_ROLES.items():
        staff = by_role[role]
        if staff.pin_hash == pin or not staff.pin_hash.startswith("$2") or not ctx.verify(pin, staff.pin_hash):
            raise RuntimeError(f"Fixture validation failed: bad bcrypt PIN hash for {role}.")
    expected_weekdays = _weekdays(WEEK_START, 10)
    starts = session.query(models.Slot.start_at).all()
    actual_days = {value.date() for (value,) in starts}
    if actual_days != set(expected_weekdays) or len(starts) != manifest["slots"]:
        raise RuntimeError("Fixture validation failed: slot dates/count do not cover ten weekdays.")
    slot_rows = session.scalars(select(models.Slot)).all()
    if any(slot.end_at <= slot.start_at for slot in slot_rows):
        raise RuntimeError("Fixture validation failed: slot end must be after start.")
    clinic_doctor_starts = [(slot.clinic_id, slot.doctor, slot.start_at) for slot in slot_rows]
    if len(set(clinic_doctor_starts)) != len(clinic_doctor_starts):
        raise RuntimeError("Fixture validation failed: duplicate clinic/doctor/start slot.")
    booked_count = sum(slot.is_booked for slot in slot_rows)
    if booked_count:
        raise RuntimeError("Fixture validation failed: unassigned slots must remain free.")
    wanjiru = session.get(models.BookingRequest, 1)
    if not wanjiru or wanjiru.status != "drafted" or wanjiru.slot_id is not None:
        raise RuntimeError("Fixture validation failed: Wanjiru request must begin as a draft.")
    slot = session.scalar(select(models.Slot).join(models.Clinic).where(
        models.Clinic.code == "DIAB", models.Slot.start_at == _clinic_local(DEMO_TODAY, time(9, 0))))
    if not slot or slot.is_booked:
        raise RuntimeError("Fixture validation failed: required DIAB 09:00 slot is not free.")
    if session.get(models.BookingRequest, 2).priority != "urgent" or session.get(models.BookingRequest, 3).priority != "check":
        raise RuntimeError("Fixture validation failed: danger demo priorities are incorrect.")
    tickets = session.scalars(select(models.QueueTicket).order_by(models.QueueTicket.number)).all()
    if [ticket.display_code for ticket in tickets] != [f"D{i:03d}" for i in range(1, 7)]:
        raise RuntimeError("Fixture validation failed: expected DIAB tickets D001-D006 only.")
    if session.scalar(select(models.QueueTicket).where(models.QueueTicket.display_code == "D007")):
        raise RuntimeError("Fixture validation failed: D007 must not be pre-created.")
    dates = {ticket.issued_at.date() for ticket in tickets}
    if dates != {DEMO_TODAY}:
        raise RuntimeError("Fixture validation failed: demo tickets must use the app's demo date.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--reset", action="store_true",
                        help="reset only a verified, unchanged generator-created demo DB")
    parser.add_argument("--database-url", help="optional SQLAlchemy SQLite URL")
    parser.add_argument("--include-stretch", action="store_true",
                        help="stretch fixtures are disabled until their schema/scope gate exists")
    args = parser.parse_args()
    if args.include_stretch:
        parser.error("--include-stretch is disabled: stretch models and scope approval are absent.")
    database_url, demo_mode = _settings_database_url(args.database_url)
    try:
        manifest, path = seed_database(database_url, args.seed, args.reset, demo_mode)
    except Exception as exc:
        raise SystemExit(f"Fixture generation failed: {exc}") from exc
    counts = ", ".join(f"{key}={value}" for key, value in manifest.items()
                        if key != "wanjiru_slot_id")
    print(f"Seed {args.seed}: {counts}; Wanjiru_DIAB_2026-12-01_09:00_slot_id="
          f"{manifest['wanjiru_slot_id']}; database={path}")
    print("Synthetic phones may be assigned; keep SMS disabled or sandboxed.")


if __name__ == "__main__":
    main()
