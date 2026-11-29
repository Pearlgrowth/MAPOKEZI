"""App-level smoke tests. The full README 20.3 flows (confirm, double-booking,
audit, role checks) live in test_inbox.py and test_auth.py."""
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_inbox_requires_auth():
    # Every data route checks the role (README section 15): no token -> 401.
    assert client.get("/api/v1/requests").status_code == 401


def test_display_board_has_no_patient_fields():
    body = client.get("/api/v1/display").json()
    text = str(body).lower()
    for forbidden in ("name", "phone", "+254", "wanjiru"):
        assert forbidden not in text
