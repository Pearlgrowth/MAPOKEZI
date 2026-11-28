#!/usr/bin/env bash
# Owner: Evans. No Docker: build frontend once, serve everything from FastAPI on 0.0.0.0:8000.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r backend/requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
python -m backend.app.init_db
# TODO(evans): seed only in demo mode
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
