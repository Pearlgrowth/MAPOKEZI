"""Mapokezi API. Run from repo root: uvicorn backend.app.main:app --reload  (Owner: Phidel)"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import ROOT, get_settings
from .routers import (audit, auth, dashboard, dev, display, health, queue, requests, slots,
                      webhooks)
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
# TODO(phidel): stretch routers (results, camps, transfers) after the scope gate.

app.add_api_websocket_route("/ws/queue", queue_socket)

# Single-machine deploy: serve the built frontend if present (npm --prefix frontend run build).
_dist: Path = ROOT / "frontend" / "dist"
if _dist.exists():
    class SPAStaticFiles(StaticFiles):
        async def get_response(self, path: str, scope):
            response = await super().get_response(path, scope)
            if response.status_code == 404:
                return await super().get_response("index.html", scope)
            return response

    app.mount("/", SPAStaticFiles(directory=_dist, html=True), name="frontend")
