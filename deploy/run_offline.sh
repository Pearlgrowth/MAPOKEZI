#!/usr/bin/env bash
# Owner: Evans. No Docker: build the frontend once, serve everything from FastAPI on 0.0.0.0:8000.
# Run from anywhere:  ./deploy/run_offline.sh
# After the first run (dependencies cached), it starts without internet.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "No .env found. Run: cp .env.example .env   (then set SECRET_KEY; keys are optional offline)" >&2
  exit 1
fi

# Read DEMO_MODE from .env without executing the file.
DEMO_MODE="$(grep -E '^DEMO_MODE=' .env | tail -n1 | cut -d= -f2- | tr -d '"'"'"' ' | tr '[:upper:]' '[:lower:]' || true)"

[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
pip install -q -r backend/requirements.txt

if [ ! -d frontend/dist ] || [ "${REBUILD_FRONTEND:-0}" = "1" ]; then
  if [ -f frontend/package-lock.json ]; then npm --prefix frontend ci --no-audit --no-fund
  else npm --prefix frontend install --no-audit --no-fund; fi
  npm --prefix frontend run build
fi

python -m backend.app.init_db

case "$DEMO_MODE" in
  1|true|yes|on)
    if [ ! -f .demo-seeded ]; then
      echo "DEMO_MODE=true: seeding fictional demo data (first run only)"
      python database/seed/generate_fixtures.py --seed 42
      touch .demo-seeded
    fi ;;
  *) echo "DEMO_MODE is not true: no demo data seeded" ;;
esac

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
echo "Mapokezi on the hospital network:  http://${IP:-<this-pc-ip>}:8000"
echo "Waiting-room display board:        http://${IP:-<this-pc-ip>}:8000/display"
exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
