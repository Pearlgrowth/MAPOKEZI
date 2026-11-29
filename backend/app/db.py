"""Database engine and sessions (owner: Solomon).

Usage in FastAPI::

    from backend.app.db import get_session

    @router.get("/x")
    def handler(session: Session = Depends(get_session)): ...

Usage in scripts::

    from backend.app.db import session_scope

    with session_scope() as session:
        ...
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DATABASE_URL = "sqlite:///./mapokezi.db"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def _set_sqlite_pragmas(dbapi_conn: Any, _record: Any) -> None:
    # Foreign keys are OFF by default in SQLite and must be set per connection.
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON")
    cur.execute("PRAGMA busy_timeout = 5000")  # wait instead of failing when another screen writes
    cur.execute("PRAGMA synchronous = NORMAL")  # safe with WAL, much faster
    cur.close()


def make_engine(url: str | None = None, *, echo: bool = False) -> Engine:
    url = url or database_url()
    kwargs: dict[str, Any] = {"echo": echo}
    if url.startswith("sqlite"):
        # FastAPI runs handlers in a thread pool.
        kwargs["connect_args"] = {"check_same_thread": False}
    eng = create_engine(url, **kwargs)
    if eng.dialect.name == "sqlite":
        event.listen(eng, "connect", _set_sqlite_pragmas)
    return eng


engine: Engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, rolled back on error."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for scripts and background jobs."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# Re-export so `from backend.app.db import Base` resolves. The ORM Base lives in
# models.py; seed/eval scripts (database/seed/generate_fixtures.py) import it from here.
from .models import Base as Base  # noqa: E402
