#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

VISIONPSY_PORT="${VISIONPSY_PORT:-8081}"
APP_PORT="${APP_PORT:-8000}"

# 1. Start local VisionPsy2-850M llama-server if not already healthy
if ! curl -sf "http://127.0.0.1:${VISIONPSY_PORT}/health" >/dev/null 2>&1; then
  echo "Starting local QVAC VisionPsy2-850M server on port ${VISIONPSY_PORT}..."
  mkdir -p logs
  "$ROOT_DIR/scripts/start_visionpsy.sh" > "$ROOT_DIR/logs/llama-server.log" 2>&1 &
  LLAMA_PID=$!
  trap 'kill $LLAMA_PID 2>/dev/null || true' EXIT

  for i in $(seq 1 60); do
    if curl -sf "http://127.0.0.1:${VISIONPSY_PORT}/health" >/dev/null 2>&1; then
      echo "VisionPsy2-850M server is ready."
      break
    fi
    sleep 0.5
  done
fi

# 2. Launch FastAPI web app (serves UI + API on port 8000)
echo "Launching SplitCheckLocal web UI at http://127.0.0.1:${APP_PORT}"
exec "$ROOT_DIR/.venv/bin/uvicorn" backend.main:app --host 127.0.0.1 --port "$APP_PORT"
