"""Auth + audit foundation tests (owner: Phidel). All data fictional."""
from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app import init_db
from backend.app import models as m
from backend.app.auth import (
    current_staff,
    decode_token,
    hash_pin,
    issue_token,
    require_role,
    verify_pin,
)
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.app.models import AuditLog, Staff


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "auth.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    with maker() as s:
        s.add(Staff(name="Demo Reception", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Staff(name="Demo Admin", role=m.StaffRole.ADMIN, pin_hash=hash_pin("5555")))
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


# --- PIN hashing -------------------------------------------------------------

def test_pin_hash_roundtrip() -> None:
    h = hash_pin("1111")
    assert h != "1111"  # never the raw PIN
    assert verify_pin("1111", h)
    assert not verify_pin("2222", h)


# --- Tokens ------------------------------------------------------------------

def test_token_roundtrip_and_tamper() -> None:
    staff = Staff(id=7, name="X", role=m.StaffRole.COUNTER, pin_hash="x")
    tok = issue_token(staff)
    payload = decode_token(tok)
    assert payload is not None
    assert payload["sub"] == 7 and payload["role"] == "counter"
    # tampering with the body invalidates the signature
    body, sig = tok.split(".", 1)
    assert decode_token(f"{body}x.{sig}") is None
    assert decode_token("garbage") is None


def test_expired_token_rejected() -> None:
    staff = Staff(id=1, name="X", role=m.StaffRole.ADMIN, pin_hash="x")
    tok = issue_token(staff)
    # move clock past the 8 h TTL
    import backend.app.auth as auth

    orig = time.time
    try:
        auth.time.time = lambda: orig() + auth.TOKEN_TTL_SECONDS + 1  # type: ignore[assignment]
        assert decode_token(tok) is None
    finally:
        auth.time.time = orig  # type: ignore[assignment]


# --- Login endpoint ----------------------------------------------------------

def test_login_ok(client: TestClient) -> None:
    r = client.post("/api/v1/auth/login", json={"pin": "1111"})
    assert r.status_code == 200
    data = r.json()
    assert data["role"] == "reception" and data["name"] == "Demo Reception"
    assert decode_token(data["token"])["role"] == "reception"


def test_login_bad_pin(client: TestClient) -> None:
    assert client.post("/api/v1/auth/login", json={"pin": "0000"}).status_code == 401


def test_ambiguous_pin_refused(client: TestClient, sessions: sessionmaker[Session]) -> None:
    # two active staff sharing a PIN must not log either one in (audit integrity)
    with sessions() as s:
        s.add(Staff(name="Clash", role=m.StaffRole.NURSE, pin_hash=hash_pin("1111")))
        s.commit()
    assert client.post("/api/v1/auth/login", json={"pin": "1111"}).status_code == 401


def test_login_writes_audit(client: TestClient, sessions: sessionmaker[Session]) -> None:
    client.post("/api/v1/auth/login", json={"pin": "5555"})
    with sessions() as s:
        rows = s.scalars(select(AuditLog).where(AuditLog.action == "login")).all()
    assert len(rows) == 1
    assert rows[0].entity == "staff" and rows[0].staff_id is not None


# --- Role enforcement --------------------------------------------------------

def test_require_role_allows_and_blocks() -> None:
    dep = require_role("reception")
    assert dep(staff={"id": 1, "name": "R", "role": "reception"})["id"] == 1
    with pytest.raises(Exception) as exc:  # HTTPException 403
        dep(staff={"id": 2, "name": "C", "role": "counter"})
    assert getattr(exc.value, "status_code", None) == 403


def test_current_staff_requires_bearer() -> None:
    with pytest.raises(Exception) as exc:
        current_staff(authorization=None)
    assert getattr(exc.value, "status_code", None) == 401


def test_audit_log_is_insert_only(sessions: sessionmaker[Session]) -> None:
    with sessions() as s:
        s.add(AuditLog(action="login", entity="staff", entity_id="1"))
        s.commit()
        row = s.scalars(select(AuditLog)).one()
        row.action = "tampered"
        with pytest.raises(m.AuditLogIsInsertOnly):  # blocked by ORM event (DB trigger backs it)
            s.commit()
