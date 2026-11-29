"""Dashboard + audit + health tests (owner: Phidel). All data fictional.

Ticket times are anchored to issued_at=now (always 'today' in Nairobi) with called/
served/done offset forward, so wait/service maths are exact and wall-clock-independent.
"""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from backend.app import init_db
from backend.app import models as m
from backend.app.auth import hash_pin
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.app.models import (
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
    db = tmp_path / "reports.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    now = datetime.now(UTC)
    with maker() as s:
        s.add(Staff(id=1, name="Admin", role=m.StaffRole.ADMIN, pin_hash=hash_pin("5555")))
        s.add(Staff(id=2, name="Rec", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Clinic(id=1, code="DIAB", name="Diabetes clinic"))
        s.add(QueueLane(id=1, code="DIAB", prefix="D", name="Diabetes", clinic_id=1))
        s.add(Counter(id=1, lane_id=1, name="Room 3"))
        s.add(Patient(id=1, full_name="Wanjiru Demo", phone="+254700000001"))
        s.add(Slot(id=1, clinic_id=1, doctor="Dr Demo", start_at=now, end_at=now + timedelta(minutes=20)))
        # two open requests (one slipped past the red SLA = dropped), one confirmed (5 min to confirm)
        s.add(BookingRequest(id=1, channel=m.Channel.SMS, status=m.RequestStatus.NEW, created_at=now))
        s.add(BookingRequest(id=2, channel=m.Channel.SMS, status=m.RequestStatus.NEW, created_at=now - timedelta(minutes=130)))
        s.add(BookingRequest(id=3, channel=m.Channel.SMS, status=m.RequestStatus.CONFIRMED, patient_id=1, slot_id=1,
                             created_at=now - timedelta(minutes=10), confirmed_at=now - timedelta(minutes=5)))
        # two served tickets: waits 10 and 20 min (median 15), both done today
        for n, wait in ((1, 10), (2, 20)):
            s.add(QueueTicket(lane_id=1, number=n, display_code=f"D00{n}", kind=m.TicketKind.WALK_IN,
                              status=m.TicketStatus.DONE, counter_id=1, issued_at=now,
                              called_at=now + timedelta(minutes=wait), served_at=now + timedelta(minutes=wait),
                              done_at=now + timedelta(minutes=wait + 5)))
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


# --- dashboard ---------------------------------------------------------------

def test_dashboard_metrics(client: TestClient) -> None:
    body = client.get("/api/v1/dashboard", headers=_tok(client, "5555")).json()
    assert body["waiting_requests"] == 2
    assert body["dropped_requests"] == 1
    assert body["median_minutes_to_confirm"] == 5.0
    assert body["median_wait_minutes"] == 15.0
    assert body["served_per_hour"] == 2.0


def test_dashboard_requires_admin(client: TestClient) -> None:
    assert client.get("/api/v1/dashboard", headers=_tok(client, "1111")).status_code == 403
    assert client.get("/api/v1/dashboard").status_code == 401


# --- audit -------------------------------------------------------------------

def test_audit_lists_and_filters(client: TestClient) -> None:
    admin = _tok(client, "5555")  # the login itself writes a staff/login audit row
    rows = client.get("/api/v1/audit", headers=admin).json()
    assert any(r["action"] == "login" and r["entity"] == "staff" for r in rows)
    staff_only = client.get("/api/v1/audit?entity=staff", headers=admin).json()
    assert staff_only and all(r["entity"] == "staff" for r in staff_only)
    assert all("full_name" not in str(r).lower() for r in rows)  # no patient names leak


def test_audit_requires_admin(client: TestClient) -> None:
    assert client.get("/api/v1/audit", headers=_tok(client, "1111")).status_code == 403


# --- health ------------------------------------------------------------------

def test_health_reports_readiness(client: TestClient) -> None:
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["claude"] in ("enabled", "disabled", "unreachable")
    assert body["sms"] in ("enabled", "disabled", "unreachable")
