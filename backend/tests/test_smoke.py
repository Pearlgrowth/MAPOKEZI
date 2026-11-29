"""Small ASGI checks; the full seeded API journey lives in test_api_workflow."""
from backend.app.main import app
from backend.tests.asgi_client import ASGIClient


def test_liveness_does_not_depend_on_database():
    response = ASGIClient(app).get("/api/v1/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_staff_routes_require_authentication():
    response = ASGIClient(app).get("/api/v1/requests")
    assert response.status_code == 401
