#!/usr/bin/env bash
# AI Smell Lab 2.1 - one-time setup (Linux/macOS).
set -euo pipefail
cd "$(dirname "$0")"
fail() { echo "[X] $*" >&2; exit 1; }
command -v python3 >/dev/null || fail "python3 not found (need 3.10+)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || fail "Python 3.10 or newer is required"
command -v node >/dev/null && command -v npm >/dev/null || fail "Node.js 20+ and npm are required (https://nodejs.org)"
node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 20 ? 0 : 1)' || fail "Node.js 20 or newer is required"
echo "[OK] $(python3 --version), node $(node --version)"
[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-api.txt || fail "Python dependency installation failed"
( cd frontend
  if [ -f package-lock.json ]; then npm ci; else echo "No package-lock.json committed; running npm install"; npm install; fi
  npm run build ) || fail "frontend install/build failed"
python -m smell_lab.cli verify || fail "artifact verification failed"
python -m api.check || fail "backend self-check failed"
echo "[OK] Setup complete. Start with ./run.sh"
