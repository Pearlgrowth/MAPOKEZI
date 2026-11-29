"""Idempotent container start: initialize missing schema, seed only empty demos."""
from __future__ import annotations

import os
import subprocess
import sys

from .config import get_settings
from .init_db import check_database, create_database, sqlite_path


def prepare_database() -> None:
    settings = get_settings()
    path = sqlite_path(settings.database_url)
    if not path.exists() or path.stat().st_size == 0:
        create_database(path)
    problems = check_database(path)
    if problems:
        raise RuntimeError("Database health check failed: " + "; ".join(problems))
    # app_setting defaults do not count as an existing populated database.
    import sqlite3
    with sqlite3.connect(path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        clinical_rows = sum(connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                            for (name,) in connection.execute(
                                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'app_setting'"
                            ))
    if clinical_rows == 0 and settings.demo_mode:
        from database.seed.generate_fixtures import seed_database
        seed_database(settings.database_url, 42, reset=False, demo_mode=True)


def main() -> None:
    prepare_database()
    os.execvp("uvicorn", ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"])


if __name__ == "__main__":
    main()
