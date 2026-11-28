#!/usr/bin/env bash
# Mapokezi nightly backup (owner: Solomon).
#
#   scripts/backup.sh                      # back up ./mapokezi.db into ./backups/
#   DB_PATH=/srv/mapokezi.db BACKUP_DIR=/mnt/usb/mapokezi KEEP=30 scripts/backup.sh
#
# Uses SQLite's online backup API, so it is safe while the app is running
# (WAL mode). Each copy is integrity-checked; old copies beyond KEEP are removed.
# Backups contain patient data: the folder is owner-only (700, files 600).
# Cron example (02:30 every night):
#   30 2 * * * cd /path/to/mapokezi && scripts/backup.sh >> backups/backup.log 2>&1
set -euo pipefail

DB_PATH="${DB_PATH:-./mapokezi.db}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
KEEP="${KEEP:-14}"
PYTHON="${PYTHON:-python3}"

if [[ ! "$KEEP" =~ ^[1-9][0-9]*$ ]]; then
  echo "backup: KEEP must be a positive integer" >&2; exit 2
fi
if [[ ! -f "$DB_PATH" ]]; then
  echo "backup: database not found: $DB_PATH" >&2; exit 1
fi

umask 077
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="$BACKUP_DIR/mapokezi-$STAMP.db"
TMP="$DEST.partial"

"$PYTHON" -I - "$DB_PATH" "$TMP" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
dst = sqlite3.connect(dst_path)
with dst:
    src.backup(dst)
src.close()
res = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.execute("PRAGMA journal_mode = DELETE")  # single self-contained file
dst.close()
if res != "ok":
    sys.exit(f"backup: integrity check failed: {res}")
PY

mv "$TMP" "$DEST"
chmod 600 "$DEST"
echo "backup: wrote $DEST ($(du -h "$DEST" | cut -f1))"

# Keep only the newest $KEEP backups.
mapfile -t OLD < <(ls -1t "$BACKUP_DIR"/mapokezi-*.db 2>/dev/null | tail -n +"$((KEEP + 1))")
for f in "${OLD[@]}"; do
  rm -f -- "$f"
  echo "backup: removed old $f"
done
