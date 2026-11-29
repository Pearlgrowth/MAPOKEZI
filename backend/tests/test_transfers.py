"""Hospital-to-hospital transfer (Module E, stretch) tests (owner: Phidel). Fictional data.

One instance holds keys for both the self hospital and a fictional partner, so it can
exercise both ends. Inbound packages are crafted with the partner's keys.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from backend.app import init_db
from backend.app import models as m
from backend.app.auth import hash_pin
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.app.models import Facility, Patient, Staff
from backend.app.services import transfer as tr

SELF_KEYS = tr.generate_keys()
PARTNER_KEYS = tr.generate_keys()


@pytest.fixture
def env(tmp_path: Path, monkeypatch) -> Path:
    keystore = tmp_path / "keystore.json"
    keystore.write_text(json.dumps({"GN-SELF": SELF_KEYS, "PARTNER": PARTNER_KEYS}))
    monkeypatch.setenv("MAPOKEZI_KEYSTORE", str(keystore))
    monkeypatch.setenv("MAPOKEZI_PACKAGES", str(tmp_path / "packages"))
    return tmp_path


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    db = tmp_path / "transfers.db"
    init_db.create_database(db, sla_yaml=tmp_path / "missing.yaml")
    eng = make_engine(f"sqlite:///{db}")
    maker = sessionmaker(bind=eng)
    with maker() as s:
        s.add(Staff(id=1, name="Rec", role=m.StaffRole.RECEPTION, pin_hash=hash_pin("1111")))
        s.add(Staff(id=2, name="Lab", role=m.StaffRole.LAB, pin_hash=hash_pin("4444")))
        s.add(Patient(id=1, full_name="Wanjiru Demo", phone="+254700000001"))
        s.add(Facility(id=1, registry_code="GN-SELF", name="Guru Nanak", is_self=True,
                       sign_public_key=SELF_KEYS["sign_pk"], box_public_key=SELF_KEYS["box_pk"]))
        s.add(Facility(id=2, registry_code="PARTNER", name="Partner Hospital", is_self=False,
                       sign_public_key=PARTNER_KEYS["sign_pk"], box_public_key=PARTNER_KEYS["box_pk"]))
        s.commit()
    yield maker
    eng.dispose()


@pytest.fixture
def client(sessions: sessionmaker[Session], env: Path) -> Iterator[TestClient]:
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


def _inbound_package(expires: datetime, *, sign_sk: str = PARTNER_KEYS["sign_sk"], sender: str = "PARTNER") -> str:
    payload = {
        "id": str(uuid4()),
        "sender": sender,
        "expires_at": expires.isoformat(),
        "bundle": tr.build_bundle({"full_name": "Imported Patient", "phone": None}, [], "referral", []),
    }
    return tr.seal(payload, sign_sk, SELF_KEYS["box_pk"])


# --- outbound ----------------------------------------------------------------

def test_outbound_create_and_download(client: TestClient) -> None:
    rec = _tok(client, "1111")
    r = client.post("/api/v1/transfers", json={"facility_registry_code": "PARTNER", "patient_id": 1,
                                               "consent_by": "Nurse Jane"}, headers=rec)
    assert r.status_code == 201 and r.json()["status"] == "created"
    tid = r.json()["id"]
    pkg = client.get(f"/api/v1/transfers/{tid}/file", headers=rec).json()["package"]
    # partner can decrypt + verify it was signed by Guru Nanak -> real sealed, signed package
    opened = tr.open_package(pkg, PARTNER_KEYS["box_sk"])
    payload = tr.verify(opened, SELF_KEYS["sign_pk"])
    assert payload["sender"] == "GN-SELF"
    assert payload["bundle"]["entry"][0]["resource"]["resourceType"] == "Patient"


# --- inbound -----------------------------------------------------------------

def test_outbound_round_trips_to_inbound_same_instance(client: TestClient) -> None:
    # The demo runs on one machine holding both facilities' keys: a package sent to PARTNER
    # must be receivable and importable here (the bug the user hit), and re-paste is blocked.
    rec = _tok(client, "1111")
    tid = client.post("/api/v1/transfers", json={"facility_registry_code": "PARTNER", "patient_id": 1,
                                                 "consent_by": "Nurse Jane"}, headers=rec).json()["id"]
    pkg = client.get(f"/api/v1/transfers/{tid}/file", headers=rec).json()["package"]
    inb = client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec)
    assert inb.status_code == 200 and inb.json()["verified"] is True
    assert client.post(f"/api/v1/transfers/{tid}/import", json={"patient_id": 1}, headers=rec).json()["status"] == "imported"
    assert client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec).status_code == 409


def test_inbound_verify_and_import(client: TestClient) -> None:
    rec = _tok(client, "1111")
    pkg = _inbound_package(datetime.now(UTC) + timedelta(days=3))
    r = client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec)
    assert r.status_code == 200 and r.json()["verified"] is True and r.json()["sender"] == "Partner Hospital"
    tid = r.json()["id"]
    imported = client.post(f"/api/v1/transfers/{tid}/import", json={"patient_id": 1}, headers=rec)
    assert imported.status_code == 200 and imported.json()["status"] == "imported"


def test_inbound_one_time_use(client: TestClient) -> None:
    rec = _tok(client, "1111")
    pkg = _inbound_package(datetime.now(UTC) + timedelta(days=3))
    assert client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec).status_code == 200
    assert client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec).status_code == 409


def test_inbound_expired_rejected(client: TestClient) -> None:
    rec = _tok(client, "1111")
    pkg = _inbound_package(datetime.now(UTC) - timedelta(days=1))
    assert client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec).status_code == 400


def test_inbound_tampered_signature_rejected(client: TestClient) -> None:
    rec = _tok(client, "1111")
    # signed by a stranger's key, but claims to be PARTNER -> signature check fails
    stranger = tr.generate_keys()
    pkg = _inbound_package(datetime.now(UTC) + timedelta(days=3), sign_sk=stranger["sign_sk"])
    assert client.post("/api/v1/transfers/inbound", json={"package": pkg}, headers=rec).status_code == 400


def test_transfers_require_auth(client: TestClient) -> None:
    assert client.post("/api/v1/transfers", json={"facility_registry_code": "PARTNER", "patient_id": 1,
                                                  "consent_by": "x"}).status_code == 401
