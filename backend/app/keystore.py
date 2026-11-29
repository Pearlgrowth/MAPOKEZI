"""Facility private keys + transfer packages — stored OUTSIDE the database (STRETCH).

Private signing/box keys never go in the DB or git (config/keys/ is gitignored). In
production only the self hospital's keys exist on its server; the demo keystore may also
hold the fictional partner facility's keys so one instance can show both ends.
Path override: MAPOKEZI_KEYSTORE / MAPOKEZI_PACKAGES (used by tests).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .config import CONFIG_DIR
from .services import transfer


def _keystore_path() -> Path:
    return Path(os.environ.get("MAPOKEZI_KEYSTORE", str(CONFIG_DIR / "keys" / "keystore.json")))


def _packages_dir() -> Path:
    return Path(os.environ.get("MAPOKEZI_PACKAGES", str(CONFIG_DIR / "keys" / "packages")))


def _load() -> dict[str, dict[str, str]]:
    p = _keystore_path()
    return json.loads(p.read_text()) if p.exists() else {}


def private_keys(registry_code: str) -> dict[str, str] | None:
    return _load().get(registry_code)


def all_keys() -> dict[str, dict[str, str]]:
    """Every key pair this instance holds (self in production; self + demo partner in the demo)."""
    return _load()


def ensure_keys(registry_code: str) -> dict[str, str]:
    """Return this facility's keys, generating + persisting them on first use (demo)."""
    store = _load()
    if registry_code not in store:
        store[registry_code] = transfer.generate_keys()
        p = _keystore_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(store, indent=2))
    return store[registry_code]


def save_package(transfer_id: str, package_b64: str) -> None:
    d = _packages_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{transfer_id}.txt").write_text(package_b64)


def load_package(transfer_id: str) -> str | None:
    f = _packages_dir() / f"{transfer_id}.txt"
    return f.read_text() if f.exists() else None
