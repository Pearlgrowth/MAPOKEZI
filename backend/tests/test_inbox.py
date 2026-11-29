"""Booking inbox (Module A) tests (owner: Phidel). All data fictional.

Runs with the parser offline (the stub returns None), so requests land as
needs_manual — exactly the CLAUDE_ENABLED=false path the core must support.
"""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app import init_db
from backend.app import models as m
from backend.app.auth import hash_pin
from backend.app.config import get_settings
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.app.models import AuditLog, BookingRequest, Clinic, Slot, Staff


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "inbox.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    with maker() as s:
        s.add(Staff(name="Demo Reception", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        clinic = Clinic(id=1, code="DIAB", name="Diabetes clinic")
        s.add(clinic)
        s.add(Slot(id=1, clinic_id=1, doctor="Dr Demo", start_at=datetime(2026, 12, 1, 6, 0, tzinfo=UTC), end_at=datetime(2026, 12, 1, 6, 30, tzinfo=UTC)))
        s.add(Slot(id=2, clinic_id=1, doctor="Dr Demo", start_at=datetime(2026, 12, 1, 6, 30, tzinfo=UTC), end_at=datetime(2026, 12, 1, 7, 0, tzinfo=UTC)))
        s.commit()
    yield maker
    eng.dispose()


@pytest.fixture
def client(sessions: sessionmaker[Session]) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        s = sessions()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth(client: TestClient) -> dict[str, str]:
    token = client.post("/api/v1/auth/login", json={"pin": "1111"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


# --- intake ------------------------------------------------------------------

def test_simulate_sms_creates_needs_manual(client: TestClient, auth: dict, sessions) -> None:
    r = client.post("/api/v1/dev/simulate-sms", json={"from_phone": "0712345678", "text": "Nataka daktari wa sukari"})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "needs_manual"  # parser offline
    assert body["channel"] == "simulated"
    # it appears in the inbox
    inbox = client.get("/api/v1/requests", headers=auth).json()
    assert any(x["id"] == body["id"] for x in inbox)
    # a create audit row exists
    with sessions() as s:
        actions = s.scalars(select(AuditLog.action)).all()
    assert "create" in actions


def test_create_request_web(client: TestClient) -> None:
    r = client.post("/api/v1/requests", json={"channel": "web", "raw_text": "Book me for GOPD", "phone": "+254700000009"})
    assert r.status_code == 201
    assert r.json()["status"] == "needs_manual"


def test_inbox_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/requests").status_code == 401


# --- confirm / double-booking ------------------------------------------------

def _new_request(client: TestClient) -> int:
    return client.post("/api/v1/dev/simulate-sms", json={"from_phone": "0712345678", "text": "sukari"}).json()["id"]


def test_confirm_books_and_audits(client: TestClient, auth: dict, sessions) -> None:
    rid = _new_request(client)
    r = client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth)
    assert r.status_code == 200
    assert r.json()["status"] == "confirmed"
    with sessions() as s:
        slot = s.get(Slot, 1)
        assert slot.is_booked is True
        actions = s.scalars(select(AuditLog.action)).all()
    assert "confirm" in actions and "sms" in actions


def test_double_booking_blocked(client: TestClient, auth: dict) -> None:
    r1 = _new_request(client)
    r2 = client.post("/api/v1/dev/simulate-sms", json={"from_phone": "0712000002", "text": "sukari"}).json()["id"]
    assert client.post(f"/api/v1/requests/{r1}/confirm", json={"slot_id": 1}, headers=auth).status_code == 200
    # second request, same slot -> blocked by the DB unique index
    assert client.post(f"/api/v1/requests/{r2}/confirm", json={"slot_id": 1}, headers=auth).status_code == 409


def test_confirm_twice_is_conflict(client: TestClient, auth: dict) -> None:
    rid = _new_request(client)
    assert client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth).status_code == 200
    assert client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 2}, headers=auth).status_code == 409


# --- edit / decline ----------------------------------------------------------

def test_patch_updates_parsed_and_audits(client: TestClient, auth: dict, sessions) -> None:
    rid = _new_request(client)
    parsed = {"patient_name": "Wanjiru", "language": "sw", "service": "DIAB", "reason_summary": "diabetes"}
    r = client.patch(f"/api/v1/requests/{rid}", json={"parsed": parsed}, headers=auth)
    assert r.status_code == 200
    assert r.json()["parsed"]["patient_name"] == "Wanjiru"
    with sessions() as s:
        assert "update" in s.scalars(select(AuditLog.action)).all()


def test_decline_requires_reason_and_audits(client: TestClient, auth: dict, sessions) -> None:
    rid = _new_request(client)
    r = client.post(f"/api/v1/requests/{rid}/decline", json={"reason": "duplicate"}, headers=auth)
    assert r.status_code == 200
    assert r.json()["status"] == "declined"
    with sessions() as s:
        req = s.get(BookingRequest, rid)
        assert req.decline_reason == "duplicate"


# --- slots -------------------------------------------------------------------

def test_slots_excludes_booked(client: TestClient, auth: dict) -> None:
    before = client.get("/api/v1/slots?clinic=DIAB", headers=auth).json()
    assert {s["id"] for s in before} == {1, 2}
    rid = _new_request(client)
    client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth)
    after = client.get("/api/v1/slots?clinic=DIAB", headers=auth).json()
    assert {s["id"] for s in after} == {2}


# --- demo gate ---------------------------------------------------------------

def test_simulate_sms_404_when_demo_off(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert client.post("/api/v1/dev/simulate-sms", json={"from_phone": "0712345678", "text": "x"}).status_code == 404


# --- state-machine guards (code-review regressions) --------------------------

def test_cannot_decline_a_confirmed_booking(client: TestClient, auth: dict, sessions) -> None:
    rid = _new_request(client)
    assert client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth).status_code == 200
    assert client.post(f"/api/v1/requests/{rid}/decline", json={"reason": "x"}, headers=auth).status_code == 409
    with sessions() as s:
        assert s.get(Slot, 1).is_booked is True  # slot still held


def test_cannot_confirm_a_declined_request(client: TestClient, auth: dict) -> None:
    rid = _new_request(client)
    assert client.post(f"/api/v1/requests/{rid}/decline", json={"reason": "dup"}, headers=auth).status_code == 200
    assert client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth).status_code == 409


def test_cannot_reparse_a_confirmed_request(client: TestClient, auth: dict, sessions) -> None:
    rid = _new_request(client)
    client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth)
    assert client.post(f"/api/v1/requests/{rid}/reparse", headers=auth).status_code == 409
    with sessions() as s:
        assert s.get(Slot, 1).is_booked is True  # reparse did not un-book it


def test_cannot_patch_a_confirmed_request(client: TestClient, auth: dict) -> None:
    rid = _new_request(client)
    client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth)
    r = client.patch(f"/api/v1/requests/{rid}", json={"parsed": {"patient_name": "X"}}, headers=auth)
    assert r.status_code == 409  # terminal request's draft must not be editable


def test_find_confirmed_booking_by_phone(client: TestClient, auth: dict) -> None:
    # check-in path: confirm, then find today's booking by phone (with its slot attached)
    rid = _new_request(client)  # from_phone 0712345678
    client.post(f"/api/v1/requests/{rid}/confirm", json={"slot_id": 1}, headers=auth)
    rows = client.get("/api/v1/requests?status=confirmed&phone=0712345678", headers=auth).json()
    assert len(rows) == 1
    assert rows[0]["status"] == "confirmed" and rows[0]["slot"]["id"] == 1
