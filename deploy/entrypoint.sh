#!/bin/sh
# Owner: Evans. Container start: create the DB once, seed fictional data only in demo mode,
# then serve API + frontend on 0.0.0.0:$PORT (8000 unless the host sets PORT, e.g. Render).
set -eu

DATA_DIR="${DATA_DIR:-/data}"
SEED_MARKER="$DATA_DIR/.demo-seeded"

python -m backend.app.init_db

case "$(printf '%s' "${DEMO_MODE:-false}" | tr '[:upper:]' '[:lower:]')" in
  1|true|yes|on)
    if [ ! -f "$SEED_MARKER" ]; then
      echo "DEMO_MODE=true: seeding fictional demo data (first start only)"
      python database/seed/generate_fixtures.py --seed 42
      python database/seed/seed_stretch.py
      python database/seed/import_synthea.py
      touch "$SEED_MARKER"
    fi
    ;;
  *)
    echo "DEMO_MODE=false: no demo data is seeded"
    ;;
esac

exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
