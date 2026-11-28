"""Smoke tests for the skeleton. TODO(phidel): add README 20.3 tests (confirm flow,
double booking blocked, ticket ordering, audit written)."""
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_inbox_lists_requests():
    r = client.get("/api/v1/requests")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_display_board_has_no_patient_fields():
    body = client.get("/api/v1/display").json()
    text = str(body).lower()
    for forbidden in ("name", "phone", "+254", "wanjiru"):
        assert forbidden not in text
