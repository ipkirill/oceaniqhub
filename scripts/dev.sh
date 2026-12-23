#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

"$ROOT/scripts/dev-backend.sh" &
BACK_PID=$!
"$ROOT/scripts/dev-frontend.sh" &
FRONT_PID=$!

cleanup() {
  kill "$BACK_PID" "$FRONT_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "OceaniqHub local:"
echo "  Dashboard  http://127.0.0.1:5173"
echo "  API        http://127.0.0.1:8000/api/snapshot"
echo "  Docs       http://127.0.0.1:8000/docs"
wait
