#!/usr/bin/env bash
# Starts the API (127.0.0.1:8000) and the web UI (127.0.0.1:3000). Usage: ./run.sh [dev]   Stop with ./stop.sh or Ctrl+C.
# Overrides: API_CMD, WEB_CMD (full commands), API_PORT, WEB_PORT.
set -uo pipefail
cd "$(dirname "$0")"
API_PORT="${API_PORT:-8000}"; WEB_PORT="${WEB_PORT:-3000}"
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
MODE=start; [ "${1:-}" = "dev" ] && MODE=dev
[ "$MODE" = start ] && [ ! -d frontend/.next ] && [ -z "${WEB_CMD:-}" ] && { echo "No production build found - using the dev server."; MODE=dev; }
API_CMD="${API_CMD:-$PY -m api --host 127.0.0.1 --port $API_PORT}"
WEB_CMD="${WEB_CMD:-npm run $MODE}"
[ -d frontend/node_modules ] || [ -n "${WEB_CMD_OVERRIDE_OK:-}" ] || [ "${WEB_CMD}" != "npm run $MODE" ] || { echo "[X] frontend packages missing - run ./setup.sh first" >&2; exit 1; }
mkdir -p .run logs
$API_CMD > logs/api.log 2>&1 & echo $! > .run/api.pid
( cd frontend && exec $WEB_CMD ) > logs/web.log 2>&1 & echo $! > .run/web.pid
cleanup() { echo; echo "Stopping..."; ./stop.sh; exit 0; }
trap cleanup INT TERM
wait_for() { # url name timeout
  for _ in $(seq 1 "$3"); do curl -s -o /dev/null "$1" && { echo "[OK] $2 is up: $1"; return 0; }; sleep 1; done
  echo "[X] $2 did not respond within $3 s - see logs/" >&2; return 1; }
wait_for "http://127.0.0.1:$API_PORT/api/v1/health" "API (docs: http://localhost:$API_PORT/docs when FastAPI is installed)" 180 || { ./stop.sh; exit 1; }
wait_for "http://127.0.0.1:$WEB_PORT" "Web UI" 240 || { ./stop.sh; exit 1; }
echo "Open http://localhost:$WEB_PORT   (Ctrl+C or ./stop.sh to stop)"
wait
