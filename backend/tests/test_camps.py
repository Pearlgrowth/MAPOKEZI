"""Camp tracker (Module D, stretch) tests (owner: Phidel). All data fictional."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import date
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
from backend.app.models import AuditLog, Camp, Patient, Staff

CSV = (
    b"name,phone,glucose_mmol,systolic\n"
    b"Wanjiru Kamau,0712345678,12.5,150\n"
    b"John Otieno,0722000000,6.0,120\n"
)


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "camps.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    with maker() as s:
        s.add(Staff(id=1, name="Nurse", role=m.StaffRole.NURSE, pin_hash=hash_pin("3333")))
        s.add(Staff(id=2, name="Rec", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Patient(id=1, full_name="Wanjiru Kamau", phone="+254712345678"))  # match target
        s.add(Camp(id=1, name="Diabetes Camp", held_on=date(2026, 11, 1)))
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


def _import(client: TestClient, nurse: dict) -> dict:
    return client.post(
        "/api/v1/camps/1/import",
        files={"file": ("list.csv", CSV, "text/csv")},
        headers=nurse,
    ).json()


def test_import_ranks_and_suggests(client: TestClient) -> None:
    nurse = _tok(client, "3333")
    summary = _import(client, nurse)
    assert summary == {"imported": 2, "suggested_matches": 1}  # Wanjiru matches by phone
    rows = client.get("/api/v1/camps/1/referrals", headers=nurse).json()
    assert [r["name"] for r in rows] == ["Wanjiru Kamau", "John Otieno"]  # high risk first
    assert rows[0]["risk_level"] == "high" and rows[1]["risk_level"] == "low"
    assert rows[0]["suggested_patient_id"] == 1  # staff confirm this match


def test_log_attempt_updates_stage_and_audits(client: TestClient, sessions) -> None:
    nurse = _tok(client, "3333")
    _import(client, nurse)
    rid = client.get("/api/v1/camps/1/referrals", headers=nurse).json()[0]["id"]
    r = client.post(f"/api/v1/referrals/{rid}/attempts", json={"outcome": "booked"}, headers=nurse)
    assert r.status_code == 200 and r.json()["stage"] == "booked" and r.json()["attempts"] == 1
    with sessions() as s:
        assert "call" in s.scalars(select(AuditLog.action)).all()


def test_three_no_answers_go_to_sms_reminder(client: TestClient) -> None:
    nurse = _tok(client, "3333")
    _import(client, nurse)
    rid = client.get("/api/v1/camps/1/referrals", headers=nurse).json()[1]["id"]
    for _ in range(2):
        client.post(f"/api/v1/referrals/{rid}/attempts", json={"outcome": "no_answer"}, headers=nurse)
    final = client.post(f"/api/v1/referrals/{rid}/attempts", json={"outcome": "no_answer"}, headers=nurse).json()
    assert final["stage"] == "sms_reminder" and final["attempts"] == 3


def test_funnel(client: TestClient) -> None:
    nurse = _tok(client, "3333")
    _import(client, nurse)
    rid = client.get("/api/v1/camps/1/referrals", headers=nurse).json()[0]["id"]
    client.post(f"/api/v1/referrals/{rid}/attempts", json={"outcome": "booked"}, headers=nurse)
    funnel = client.get("/api/v1/camps/1/funnel", headers=nurse).json()
    assert funnel == {"screened": 2, "called": 1, "booked": 1, "attended": 0}


def test_camps_require_nurse(client: TestClient) -> None:
    assert client.get("/api/v1/camps/1/referrals", headers=_tok(client, "1111")).status_code == 403
    assert client.get("/api/v1/camps/1/referrals").status_code == 401
