"""Result status (Module C, stretch) tests (owner: Phidel). All data fictional.

Asserts status/flags only — there is no result-value field anywhere.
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
from backend.app.models import LabTest, Patient, Staff, TestCatalog, TestEvent


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "results.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    now = datetime.now(UTC)
    with maker() as s:
        s.add(Staff(id=1, name="Rec", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Staff(id=2, name="Lab", role=m.StaffRole.LAB, pin_hash=hash_pin("4444")))
        s.add(Patient(id=1, full_name="Wanjiru Demo", phone="+254700000001"))
        s.add(TestCatalog(code="HBA1C", name="HbA1c", ready_within_hours=24))
        s.flush()  # ensure patient + catalog exist before the lab_test FKs
        # overdue: ordered 30h ago, still not ready
        s.add(LabTest(id=1, patient_id=1, test_code="HBA1C", ordered_at=now - timedelta(hours=30),
                      current_stage=m.LabStage.ORDERED))
        # missing: sample collected 5h ago, not received (limit 4h)
        s.add(LabTest(id=2, patient_id=1, test_code="HBA1C", ordered_at=now - timedelta(hours=6),
                      current_stage=m.LabStage.SAMPLE_COLLECTED))
        s.add(TestEvent(lab_test_id=2, stage=m.LabStage.SAMPLE_COLLECTED, at=now - timedelta(hours=5)))
        # ok: just ordered
        s.add(LabTest(id=3, patient_id=1, test_code="HBA1C", ordered_at=now - timedelta(hours=1),
                      current_stage=m.LabStage.ORDERED))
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


def test_search_returns_flags_and_no_values(client: TestClient) -> None:
    rows = client.get("/api/v1/results/search?q=Wanjiru", headers=_tok(client, "1111")).json()
    flags = {r["lab_test_id"]: r["flag"] for r in rows}
    assert flags == {1: "overdue", 2: "missing", 3: "ok"}
    # status only: no result-value field anywhere in the payload
    assert all("value" not in str(k).lower() for r in rows for k in r)


def test_search_by_phone(client: TestClient) -> None:
    rows = client.get("/api/v1/results/search?q=0700000001", headers=_tok(client, "1111")).json()
    assert len(rows) == 3


def test_lab_records_stage(client: TestClient) -> None:
    r = client.post("/api/v1/tests/3/events", json={"stage": "received_in_lab"}, headers=_tok(client, "4444"))
    assert r.status_code == 200
    assert r.json()["current_stage"] == "received_in_lab"
    assert any(e["stage"] == "received_in_lab" for e in r.json()["stages"])


def test_reception_cannot_record_stage(client: TestClient) -> None:
    assert client.post("/api/v1/tests/3/events", json={"stage": "ready"}, headers=_tok(client, "1111")).status_code == 403


def test_escalate_and_list(client: TestClient, sessions) -> None:
    r = client.post("/api/v1/tests/1/escalate", json={"reason": "overdue", "note": "please check"},
                    headers=_tok(client, "1111"))
    assert r.status_code == 200 and r.json()["reason"] == "overdue"
    open_list = client.get("/api/v1/escalations?status=open", headers=_tok(client, "4444")).json()
    assert any(e["lab_test_id"] == 1 for e in open_list)
    from sqlalchemy import select

    from backend.app.models import AuditLog
    with sessions() as s:
        assert "escalate" in s.scalars(select(AuditLog.action)).all()


def test_search_does_not_leak_phoneless_patients(client: TestClient, sessions) -> None:
    from backend.app.models import LabTest, Patient
    with sessions() as s:
        s.add(Patient(id=99, full_name="Unrelated Person"))  # no phone
        s.flush()
        s.add(LabTest(id=99, patient_id=99, test_code="HBA1C",
                      ordered_at=datetime.now(UTC), current_stage=m.LabStage.ORDERED))
        s.commit()
    rows = client.get("/api/v1/results/search?q=Wanjiru", headers=_tok(client, "1111")).json()
    assert rows and all(r["patient_id"] == 1 for r in rows)  # not the phone-less patient 99


def test_results_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/results/search?q=x").status_code == 401
    assert client.get("/api/v1/escalations").status_code == 401
