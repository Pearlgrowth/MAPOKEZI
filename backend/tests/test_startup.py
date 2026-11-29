from types import SimpleNamespace

from sqlalchemy import create_engine, text

from backend.app import startup


def test_startup_initializes_once_then_preserves_existing_demo_database(tmp_path, monkeypatch):
    path = tmp_path / "restart.db"
    settings = SimpleNamespace(database_url=f"sqlite:///{path}", demo_mode=True)
    monkeypatch.setattr(startup, "get_settings", lambda: settings)
    startup.prepare_database()
    engine = create_engine(settings.database_url)
    with engine.connect() as connection:
        before = connection.execute(text("SELECT COUNT(*) FROM patient")).scalar_one()
        tickets = connection.execute(text("SELECT COUNT(*) FROM queue_ticket")).scalar_one()
    startup.prepare_database()
    with engine.connect() as connection:
        after = connection.execute(text("SELECT COUNT(*) FROM patient")).scalar_one()
        tickets_after = connection.execute(text("SELECT COUNT(*) FROM queue_ticket")).scalar_one()
    engine.dispose()
    assert before == after == 300
    assert tickets == tickets_after == 6
