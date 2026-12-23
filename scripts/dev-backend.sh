#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
  "$(command -v python3.11 || command -v python3)" -m venv .venv
  .venv/bin/pip install -r backend/requirements.txt
fi

export PYTHONPATH="$ROOT/backend"
cd "$ROOT/backend"
exec "$ROOT/.venv/bin/python" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
