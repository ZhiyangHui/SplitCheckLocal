#!/usr/bin/env bash
# Launch local QVAC VisionPsy2-850M via llama-server with Metal offload and non-thinking mode.
# Inputs: Optional MODEL_FILE, MMPROJ_FILE, VISIONPSY_HOST, and VISIONPSY_PORT env vars.
# Outputs: OpenAI-compatible multimodal HTTP server on http://127.0.0.1:8081 by default.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
MODEL_FILE="${MODEL_FILE:-$ROOT_DIR/models/VisionPsy2-850M-q8_0.gguf}"
MMPROJ_FILE="${MMPROJ_FILE:-$ROOT_DIR/models/mmproj-VisionPsy2-850M-q8.gguf}"
PORT="${VISIONPSY_PORT:-8081}"
HOST="${VISIONPSY_HOST:-127.0.0.1}"

if [[ ! -f "$MODEL_FILE" || ! -f "$MMPROJ_FILE" ]]; then
  echo "Model files not found. Run: .venv/bin/python scripts/download_model.py"
  exit 1
fi

echo "Starting local QVAC VisionPsy2-850M llama-server on http://${HOST}:${PORT} ..."
exec llama-server \
  --model "$MODEL_FILE" \
  --mmproj "$MMPROJ_FILE" \
  --host "$HOST" \
  --port "$PORT" \
  --ctx-size 16384 \
  --n-gpu-layers 99 \
  --image-min-tokens 64 \
  --image-max-tokens 16384 \
  --jinja \
  --chat-template-kwargs '{"enable_thinking":false}'
