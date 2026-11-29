"""Mapokezi API. Run from repo root: uvicorn backend.app.main:app --reload  (Owner: Phidel)"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import ROOT, get_settings
from .routers import (
    audit,
    auth,
    camps,
    dashboard,
    dev,
    display,
    health,
    queue,
    requests,
    results,
    slots,
    transfers,
    webhooks,
)
from .ws import queue_socket

settings = get_settings()
app = FastAPI(title="Mapokezi API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = "/api/v1"
for r in (auth, requests, slots, queue, display, webhooks, dashboard, audit, health):
    app.include_router(r.router, prefix=API)
if settings.demo_mode:
    app.include_router(dev.router, prefix=API)

# Stretch routers (README 13.2) - enabled after the organisers' scope gate.
for r in (results, camps, transfers):
    app.include_router(r.router, prefix=API)

app.add_api_websocket_route("/ws/queue", queue_socket)

# Single-machine deploy: serve the built frontend if present (npm --prefix frontend run build).
# Static assets are served directly; any other non-API path returns index.html so the
# client-side router handles /display, /inbox, etc. (and page refreshes) correctly.
_dist: Path = ROOT / "frontend" / "dist"
if _dist.exists():
    if (_dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith(("api/", "ws/")):
            raise HTTPException(status_code=404)
        candidate = _dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
