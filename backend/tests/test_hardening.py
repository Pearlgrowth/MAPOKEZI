"""Hardening checks (owner: Phidel). Security posture, not feature behaviour."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

# Intentionally public (README 13): liveness and the waiting-room board (codes only),
# plus login itself. Everything else that reads data must require a token.
PUBLIC_GET = {"/api/v1/health", "/api/v1/display"}


def _get_paths() -> list[str]:
    spec = app.openapi()
    return [p for p, ops in spec["paths"].items() if "get" in ops and p.startswith("/api/")]


def test_every_data_get_route_requires_auth() -> None:
    checked = 0
    for path in _get_paths():
        if path in PUBLIC_GET:
            continue
        concrete = re.sub(r"\{[^}]+\}", "1", path)  # fill path params
        resp = client.get(concrete)
        assert resp.status_code == 401, f"{concrete} is not auth-guarded (got {resp.status_code})"
        checked += 1
    assert checked >= 4  # requests, requests/{id}, slots, queue/{lane}, dashboard, audit


def test_public_routes_stay_open() -> None:
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/display").status_code == 200


def test_cors_restricted_to_configured_origin() -> None:
    # a disallowed origin must not be echoed back as allowed
    r = client.get(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers.get("access-control-allow-origin") != "https://evil.example"
