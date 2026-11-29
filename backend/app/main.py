"""Mapokezi API. Run from repo root: uvicorn backend.app.main:app --reload  (Owner: Phidel)"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.types import Scope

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
app = FastAPI(title="Seva Desk API", version="0.1.0")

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
class SPAStaticFiles(StaticFiles):
    """Serve the React app; unknown non-API paths (e.g. /display on refresh) get index.html."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except (HTTPException, StarletteHTTPException) as exc:
            if exc.status_code != 404 or path.startswith(("api/", "ws/")):
                raise
            return await super().get_response("index.html", scope)


_dist: Path = ROOT / "frontend" / "dist"
if _dist.exists():
    app.mount("/", SPAStaticFiles(directory=_dist, html=True), name="frontend")
