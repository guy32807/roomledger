#!/bin/bash
# Starts the database (5544), the API (8500), the worker and the web app (3500). Ctrl+C stops all but the database.
set -e
cd "$(dirname "$0")"

for port in 8500 3500; do
  if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null; then
    echo "Port $port is already in use."
    exit 1
  fi
done

./db.sh start
(cd api && uv sync -q && uv run python -m app.migrate && uv run python -m app.seed)
[ -d web/node_modules ] || (cd web && npm install --no-audit --no-fund)

pids=""
trap 'kill $pids 2>/dev/null' EXIT
trap 'exit 0' INT TERM

# Live updates keep connections open, so give them one second to close when the code changes.
(cd api && exec .venv/bin/uvicorn app.main:app --port 8500 --reload --reload-dir app --timeout-graceful-shutdown 1) &
pids="$pids $!"
(cd api && exec .venv/bin/python -m app.worker) &
pids="$pids $!"
(cd web && exec node_modules/.bin/next dev -p 3500) &
pids="$pids $!"

for _ in $(seq 240); do
  curl -sf -o /dev/null http://127.0.0.1:8500/api/health && curl -sf -o /dev/null http://localhost:3500/login && break
  sleep 0.5
done
echo
echo "Ready: open http://localhost:3500 and keep this window open. Press Ctrl+C to stop."
wait
