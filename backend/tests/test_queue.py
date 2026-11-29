"""Check-in queue (Module B) tests (owner: Phidel). All data fictional."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app import init_db
from backend.app import models as m
from backend.app.auth import hash_pin
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.app.models import (
    AuditLog,
    BookingRequest,
    Clinic,
    Counter,
    Patient,
    QueueLane,
    QueueTicket,
    Slot,
    Staff,
)


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "queue.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    now = datetime.now(UTC)
    with maker() as s:
        s.add(Staff(id=1, name="Rec", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Staff(id=2, name="Cnt", role=m.StaffRole.COUNTER, pin_hash=hash_pin("2222")))
        s.add(Clinic(id=1, code="DIAB", name="Diabetes clinic"))
        s.add(QueueLane(id=1, code="DIAB", prefix="D", name="Diabetes", clinic_id=1))
        s.add(Counter(id=1, lane_id=1, name="Room 3"))
        s.add(Patient(id=1, full_name="Wanjiru Demo", phone="+254700000001"))
        s.add(Slot(id=1, clinic_id=1, doctor="Dr Demo", start_at=now - timedelta(minutes=5), end_at=now + timedelta(minutes=15)))
        s.add(BookingRequest(id=1, channel=m.Channel.SIMULATED, patient_id=1, status=m.RequestStatus.CONFIRMED, slot_id=1, confirmed_at=now))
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


def _tok(client: TestClient, pin: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'pin': pin}).json()['token']}"}


@pytest.fixture
def rec(client: TestClient) -> dict[str, str]:
    return _tok(client, "1111")


@pytest.fixture
def cnt(client: TestClient) -> dict[str, str]:
    return _tok(client, "2222")


# --- check-in ----------------------------------------------------------------

def test_walk_in_checkin_issues_code(client: TestClient, rec: dict) -> None:
    r = client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "Juma"}, headers=rec)
    assert r.status_code == 201
    body = r.json()
    assert body["display_code"] == "D001" and body["kind"] == "walk_in" and body["status"] == "waiting"


def test_ticket_numbers_increment(client: TestClient, rec: dict) -> None:
    codes = [
        client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": f"W{i}"}, headers=rec).json()["display_code"]
        for i in range(3)
    ]
    assert codes == ["D001", "D002", "D003"]


def test_booked_checkin_marks_checked_in(client: TestClient, rec: dict, sessions) -> None:
    r = client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "booking_request_id": 1}, headers=rec)
    assert r.status_code == 201 and r.json()["kind"] == "booked"
    with sessions() as s:
        assert s.get(BookingRequest, 1).status == m.RequestStatus.CHECKED_IN


def test_checkin_requires_reception(client: TestClient, cnt: dict) -> None:
    # counter role cannot check in (reception/admin only)
    assert client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "X"}, headers=cnt).status_code == 403


# --- ordering ----------------------------------------------------------------

def test_call_next_urgent_first(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "First"}, headers=rec)
    second = client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "Urgent"}, headers=rec).json()
    client.patch(f"/api/v1/queue/tickets/{second['id']}/priority", json={"priority": "urgent"}, headers=rec)
    called = client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json()
    assert called["display_code"] == second["display_code"]  # urgent jumps the queue
    assert called["status"] == "called" and called["counter"] == "Room 3"


def test_call_next_empty_returns_null(client: TestClient, cnt: dict) -> None:
    assert client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json() is None


def test_list_counters(client: TestClient, cnt: dict) -> None:
    rows = client.get("/api/v1/queue/counters", headers=cnt).json()
    assert any(r["id"] == 1 and r["lane"] == "DIAB" and r["is_open"] for r in rows)


def test_call_next_blocked_while_busy(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "A"}, headers=rec)
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "B"}, headers=rec)
    assert client.post("/api/v1/queue/counters/1/call-next", headers=cnt).status_code == 200
    # second call while one ticket is in progress at the counter -> 409
    assert client.post("/api/v1/queue/counters/1/call-next", headers=cnt).status_code == 409


def test_booked_checkin_audits_the_booking_update(client: TestClient, rec: dict, sessions) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "booking_request_id": 1}, headers=rec)
    with sessions() as s:
        rows = [
            (a.entity, a.action)
            for a in s.scalars(select(AuditLog)).all()
        ]
    assert ("booking_request", "update") in rows  # the confirmed->checked_in change is audited


# --- lifecycle ---------------------------------------------------------------

def test_counter_lifecycle_and_audit(client: TestClient, rec: dict, cnt: dict, sessions) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "Juma"}, headers=rec)
    called = client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json()
    tid = called["id"]
    assert client.post(f"/api/v1/queue/tickets/{tid}/start", headers=cnt).json()["status"] == "serving"
    assert client.post(f"/api/v1/queue/tickets/{tid}/done", headers=cnt).json()["status"] == "done"
    with sessions() as s:
        t = s.get(QueueTicket, tid)
        assert t.served_at is not None and t.done_at is not None
        assert {"create", "call", "start", "done"} <= set(s.scalars(select(AuditLog.action)).all())


def test_recall_to_no_show(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "Juma"}, headers=rec)
    called = client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json()
    tid = called["id"]
    # max_recalls = 3: first two recalls stay 'called', the 3rd flips to no_show (README 8.1 #4)
    assert client.post(f"/api/v1/queue/tickets/{tid}/recall", headers=cnt).json()["status"] == "called"
    assert client.post(f"/api/v1/queue/tickets/{tid}/recall", headers=cnt).json()["status"] == "called"
    assert client.post(f"/api/v1/queue/tickets/{tid}/recall", headers=cnt).json()["status"] == "no_show"


def test_skip_returns_to_waiting(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "Juma"}, headers=rec)
    tid = client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json()["id"]
    assert client.post(f"/api/v1/queue/tickets/{tid}/skip", headers=cnt).json()["status"] == "waiting"


# --- waiting list + display --------------------------------------------------

def test_waiting_list_positions(client: TestClient, rec: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "A"}, headers=rec)
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "B"}, headers=rec)
    rows = client.get("/api/v1/queue/DIAB", headers=rec).json()
    assert [r["position"] for r in rows] == [1, 2]


def test_lane_list_includes_the_counters_current_ticket(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "A"}, headers=rec)
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "walk_in_name": "B"}, headers=rec)
    called = client.post("/api/v1/queue/counters/1/call-next", headers=cnt).json()
    rows = client.get("/api/v1/queue/DIAB", headers=cnt).json()
    waiting = [r for r in rows if r["status"] == "waiting"]
    current = [r for r in rows if r["status"] in ("called", "serving")]
    assert [r["position"] for r in waiting] == [1]
    assert [(r["id"], r["counter"]) for r in current] == [(called["id"], "Room 3")]
    client.post(f"/api/v1/queue/tickets/{called['id']}/start", headers=cnt)
    rows = client.get("/api/v1/queue/DIAB", headers=cnt).json()
    assert any(r["id"] == called["id"] and r["status"] == "serving" for r in rows)


def test_display_is_codes_only(client: TestClient, rec: dict, cnt: dict) -> None:
    client.post("/api/v1/queue/checkin", json={"lane": "DIAB", "booking_request_id": 1}, headers=rec)
    client.post("/api/v1/queue/counters/1/call-next", headers=cnt)
    body = client.get("/api/v1/display").json()
    assert body["now_serving"] and body["now_serving"][0]["code"].startswith("D")
    blob = str(body).lower()
    for forbidden in ("wanjiru", "+254", "phone", "full_name"):
        assert forbidden not in blob
