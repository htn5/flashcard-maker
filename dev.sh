#!/usr/bin/env bash
# Opens Anki, starts the backend and frontend, opens the app in your browser,
# and stops both servers when you press Ctrl+C (Anki is left open).
set -u
cd "$(dirname "$0")"

cleanup() {
  trap - INT TERM EXIT
  kill 0 2>/dev/null
}
trap cleanup INT TERM EXIT

# Anki must be running for the export. Does nothing if it is already open.
open -a Anki || echo "Could not open Anki: start it yourself before exporting."

uv run uvicorn app.main:app --app-dir backend --reload --port 8000 &
(cd frontend && pnpm dev) &

# Wait for the frontend to answer, then open it.
until curl -s -o /dev/null http://localhost:3000; do sleep 1; done
[ -z "${NO_BROWSER:-}" ] && open http://localhost:3000

wait
