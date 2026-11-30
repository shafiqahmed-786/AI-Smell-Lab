#!/usr/bin/env bash
cd "$(dirname "$0")"
for f in .run/api.pid .run/web.pid; do
  if [ -f "$f" ]; then pid=$(cat "$f"); kill -- -"$pid" 2>/dev/null || kill "$pid" 2>/dev/null; pkill -P "$pid" 2>/dev/null; rm -f "$f"; fi
done
for port in "${API_PORT:-8000}" "${WEB_PORT:-3000}"; do
  if command -v fuser >/dev/null; then fuser -k "$port"/tcp >/dev/null 2>&1; elif command -v lsof >/dev/null; then kill $(lsof -ti tcp:"$port") 2>/dev/null; fi
done
echo "Stopped."
