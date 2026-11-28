"""Create the Mapokezi database from database/schema.sql and views.sql.

    python -m backend.app.init_db            # create if missing; refuses to touch an existing DB
    python -m backend.app.init_db --reset    # delete and rebuild (only when DEMO_MODE=true)
    python -m backend.app.init_db --check    # verify an existing DB: integrity, FKs, tables

Owner: Solomon. Reads DATABASE_URL (default sqlite:///./mapokezi.db).
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

from backend.app.db import database_url

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_SQL = ROOT / "database" / "schema.sql"
VIEWS_SQL = ROOT / "database" / "views.sql"
SLA_YAML = ROOT / "config" / "sla.yaml"

REQUIRED_TABLES = frozenset(
    {
        "app_setting", "staff", "patient", "audit_log", "clinic", "slot", "booking_request",
        "queue_lane", "counter", "queue_ticket", "test_catalog", "lab_test", "test_event",
        "escalation", "camp", "camp_referral", "call_attempt", "facility", "transfer",
    }
)  # fmt: skip
REQUIRED_VIEWS = frozenset({"v_inbox", "v_queue_waiting", "v_queue_metrics"})


class InitDbError(RuntimeError):
    pass


def sqlite_path(url: str) -> Path:
    u = make_url(url)
    if u.get_backend_name() != "sqlite" or not u.database or u.database == ":memory:":
        raise InitDbError(f"init_db only supports a SQLite file, got {u.render_as_string(hide_password=True)}")
    return Path(u.database).resolve()


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def load_sla_settings(path: Path = SLA_YAML) -> dict[str, str]:
    """Read amber/red minutes from config/sla.yaml if it exists.

    Accepts ``amber_minutes``/``red_minutes`` at the top level or under ``inbox:``.
    Missing file or keys keep the schema defaults (60 / 120).
    """
    if not path.exists():
        return {}
    import yaml  # optional until config/ exists

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    section = data.get("inbox", data) if isinstance(data, dict) else {}
    out: dict[str, str] = {}
    for key in ("amber_minutes", "red_minutes"):
        val = section.get(key) if isinstance(section, dict) else None
        if val is not None:
            if not isinstance(val, int) or val <= 0:
                raise InitDbError(f"{path.name}: {key} must be a positive integer")
            out[f"sla_{key}"] = str(val)
    if "sla_amber_minutes" in out and "sla_red_minutes" in out:
        if int(out["sla_amber_minutes"]) >= int(out["sla_red_minutes"]):
            raise InitDbError(f"{path.name}: amber_minutes must be less than red_minutes")
    return out


def apply_settings(conn: sqlite3.Connection, settings: dict[str, str]) -> None:
    conn.executemany(
        "INSERT INTO app_setting(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        settings.items(),
    )


def create_database(path: Path, *, sla_yaml: Path = SLA_YAML) -> None:
    if path.exists() and path.stat().st_size > 0:
        raise InitDbError(f"{path.name} already exists. Use --reset (demo only) or --check.")
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA_SQL.read_text(encoding="utf-8"))
        conn.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
        apply_settings(conn, load_sla_settings(sla_yaml))
        conn.commit()
    except Exception:
        conn.close()
        path.unlink(missing_ok=True)  # never leave a half-built database behind
        raise
    conn.close()
    try:
        os.chmod(path, 0o600)  # patient data: owner read/write only
    except OSError:
        pass


def check_database(path: Path) -> list[str]:
    """Return a list of problems; empty means healthy."""
    if not path.exists():
        return [f"{path.name} does not exist"]
    problems: list[str] = []
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if (res := conn.execute("PRAGMA integrity_check").fetchone()[0]) != "ok":
            problems.append(f"integrity_check: {res}")
        if fk := conn.execute("PRAGMA foreign_key_check").fetchall():
            problems.append(f"foreign_key_check: {len(fk)} broken reference(s)")
        objs = dict(conn.execute("SELECT name, type FROM sqlite_master").fetchall())
        if missing := sorted(REQUIRED_TABLES - {n for n, t in objs.items() if t == "table"}):
            problems.append(f"missing tables: {', '.join(missing)}")
        if missing := sorted(REQUIRED_VIEWS - {n for n, t in objs.items() if t == "view"}):
            problems.append(f"missing views: {', '.join(missing)}")
        for trig in ("audit_no_update", "audit_no_delete"):
            if objs.get(trig) != "trigger":
                problems.append(f"missing trigger: {trig}")
    finally:
        conn.close()
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--reset", action="store_true", help="delete and rebuild (requires DEMO_MODE=true)")
    g.add_argument("--check", action="store_true", help="check an existing database")
    args = ap.parse_args(argv)

    try:
        path = sqlite_path(database_url())
        if args.check:
            problems = check_database(path)
            for p in problems:
                print(f"FAIL {p}", file=sys.stderr)
            print("OK database is healthy" if not problems else f"{len(problems)} problem(s)")
            return 1 if problems else 0
        if args.reset:
            if not _truthy(os.environ.get("DEMO_MODE")):
                raise InitDbError("--reset deletes all data and is only allowed with DEMO_MODE=true")
            for suffix in ("", "-wal", "-shm"):
                Path(f"{path}{suffix}").unlink(missing_ok=True)
        create_database(path)
    except InitDbError as e:
        print(f"init_db: {e}", file=sys.stderr)
        return 2
    print(f"Created {path.name} from schema.sql and views.sql")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
