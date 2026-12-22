#!/bin/sh
# Demo server for the browser tests: the real backend, the built frontend and synthetic data.
#
#   sh frontend/e2e/serve.sh [port]      default port 8000; stop it with Ctrl+C
#
# Everything lives in a temporary folder, so neither the repository nor a local database is touched. Filling the
# database takes a minute; the result is kept and used again until the code that produced it, or the date, changes.
# Accounts: admin, rahbar, operator. Password: $E2E_PASSWORD (default below). With $E2E_DATABASE a copy of that
# SQLite file is used and no data is made.
set -eu

PORT="${1:-8000}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CACHE="${E2E_CACHE:-${TMPDIR:-/tmp}/tta-e2e}"
WORK="$CACHE/server-$PORT"
PASSWORD="${E2E_PASSWORD:-demo-parol-2026}"
PYTHON="$ROOT/backend/.venv/bin/python"
[ -x "$PYTHON" ] || PYTHON=python3

export COOKIE_SECURE=false LOGIN_MAX_ATTEMPTS=1000

cd "$ROOT/backend"
KEY="$(cat app/models/*.py app/db/*.py app/db/migrations/versions/*.py app/db/seed_data/* app/services/*.py \
  app/services/importers/*.py app/services/normalize/*.py app/services/matching/*.py app/services/metrics/daily.py \
  ../sintetik/*.py | sha1sum | cut -c1-12)-$(date +%F)"
DEMO="$CACHE/demo-$KEY"
DATABASE="${E2E_DATABASE:-$DEMO/panel.sqlite3}"
if [ -z "${E2E_DATABASE:-}" ] && [ ! -f "$DEMO/ready" ]; then
  echo "Demo ma'lumot tayyorlanyapti: $DEMO"
  rm -rf "$DEMO"
  mkdir -p "$DEMO"
  export DATABASE_URL="sqlite:///$DEMO/panel.sqlite3" DATA_DIR="$DEMO/data"
  "$PYTHON" -m alembic upgrade head
  "$PYTHON" -m app.cli demo --password "$PASSWORD" --folder "$DEMO/fayllar"
  touch "$DEMO/ready"
fi

rm -rf "$WORK"
mkdir -p "$WORK/data"
cp "$DATABASE" "$WORK/panel.sqlite3"
(cd "$ROOT/frontend" && npx vite build --outDir "$WORK/dist" --emptyOutDir --logLevel warn)

export DATABASE_URL="sqlite:///$WORK/panel.sqlite3" DATA_DIR="$WORK/data" FRONTEND_DIST="$WORK/dist"
exec "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning
