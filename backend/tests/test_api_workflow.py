from collections.abc import Iterator
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import models
from backend.app.db import get_session, make_engine
from backend.app.main import app
from backend.tests.asgi_client import ASGIClient
from database.seed.generate_fixtures import seed_database


def test_demo_patient_journey_offline_d007_and_double_booking(tmp_path, monkeypatch):
    db_path = tmp_path / "journey.db"
    seed_database(f"sqlite:///{db_path}", 42, reset=False, demo_mode=True)
    engine = make_engine(f"sqlite:///{db_path}")

    def session_override() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    monkeypatch.setattr("backend.app.config.get_settings", lambda: type("Settings", (), {
        "demo_mode": True, "demo_date": date(2026, 12, 1),
        "demo_time": "08:20", "timezone": "Africa/Nairobi", "claude_enabled": False,
        "sms_enabled": False, "secret_key": "change-me", "allowed_origins": "http://localhost:5173",
        "anthropic_api_key": "", "anthropic_model": "claude-haiku-5-5",
    })())
    app.dependency_overrides[get_session] = session_override
    client = ASGIClient(app)
    try:
        assert client.get("/api/v1/requests").status_code == 401
        assert client.post("/api/v1/auth/login", json={"pin": "9999"}).status_code == 401
        reception = client.post("/api/v1/auth/login", json={"pin": "1111"}).json()
        counter = client.post("/api/v1/auth/login", json={"pin": "2222"}).json()
        admin = client.post("/api/v1/auth/login", json={"pin": "5555"}).json()
        reception_headers = {"Authorization": f"Bearer {reception['token']}"}
        counter_headers = {"Authorization": f"Bearer {counter['token']}"}
        admin_headers = {"Authorization": f"Bearer {admin['token']}"}
        assert client.get("/api/v1/requests", headers=counter_headers).status_code == 403

        inbox_before = client.get("/api/v1/requests", headers=reception_headers).json()
        before = len(inbox_before)
        assert next(row for row in inbox_before if row["id"] == 2)["sla_colour"] == "red"
        assert next(row for row in inbox_before if row["id"] == 3)["sla_colour"] == "amber"
        simulated = client.post("/api/v1/dev/simulate-sms", headers=reception_headers,
                                json={"from_phone": "0712345678", "text": "Habari, nataka sukari kesho asubuhi. Naitwa Amina."})
        assert simulated.status_code == 201
        assert simulated.json()["status"] == "needs_manual"
        assert len(client.get("/api/v1/requests", headers=reception_headers).json()) == before + 1
        negated = client.post("/api/v1/dev/simulate-sms", headers=reception_headers,
                              json={"from_phone": "0712345678", "text": "No bleeding"})
        assert negated.json()["priority"] == "check"
        urgent = client.post("/api/v1/dev/simulate-sms", headers=reception_headers,
                             json={"from_phone": "0711111112", "text": "My sister has chest pain now."})
        assert urgent.json()["priority"] == "urgent"
        assert client.get("/api/v1/requests", headers=reception_headers).json()[0]["priority"] == "urgent"

        with Session(engine) as session:
            wanjiru = session.get(models.BookingRequest, 1)
            # Find the seed's required slot through its clinic and UTC start.
            slot = session.scalar(select(models.Slot).join(models.Clinic).where(
                models.Clinic.code == "DIAB", models.Slot.start_at == datetime.fromisoformat("2026-12-01T06:00:00+00:00")))
            slot_id = slot.id
        draft = client.get("/api/v1/requests/1", headers=reception_headers).json()["parsed"]
        draft["patient_name"] = "Wanjiru"
        edited = client.patch("/api/v1/requests/1", headers=reception_headers,
                              json={"parsed": draft})
        assert edited.status_code == 200
        confirmed = client.post("/api/v1/requests/1/confirm", headers=reception_headers,
                                json={"slot_id": slot_id})
        assert confirmed.status_code == 200, confirmed.text
        assert client.get("/api/v1/slots?clinic=DIAB", headers=reception_headers).json()
        with Session(engine) as session:
            assert session.get(models.Slot, slot_id).is_booked is True

        duplicate = client.post("/api/v1/dev/simulate-sms", headers=reception_headers,
                                json={"from_phone": "0711111111", "text": "I need a diabetes clinic appointment tomorrow morning. My name is Amina. My number is 0711 111 111."}).json()
        assert client.post(f"/api/v1/requests/{duplicate['id']}/confirm", headers=reception_headers,
                           json={"slot_id": slot_id}).status_code == 409

        ticket = client.post("/api/v1/queue/checkin", headers=reception_headers,
                             json={"lane": "DIAB", "booking_request_id": 1}).json()
        assert ticket["display_code"] == "D007"
        assert client.post("/api/v1/queue/checkin", headers=reception_headers,
                           json={"lane": "DIAB", "booking_request_id": 1}).status_code == 409
        called = client.post("/api/v1/queue/counters/3/call-next", headers=counter_headers)
        assert called.status_code == 200 and called.json()["display_code"] == "D007"
        display = client.get("/api/v1/display").json()
        assert "D007" in [item["code"] for item in display["now_serving"]]
        serialized = str(display).lower()
        assert all(value not in serialized for value in ("wanjiru", "+254", "phone", "raw_text", "name"))
        assert client.get("/api/v1/dashboard", headers=admin_headers).json()["waiting_requests"] >= before
        with Session(engine) as session:
            actions = set(session.scalars(select(models.AuditLog.action)).all())
            assert {"create", "confirm", "checkin", "call"} <= actions
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
