#!/usr/bin/env bash
set -euo pipefail

MODEL_NAME="${1:-enterprise-gemma4}"
BASE_MODEL="${BASE_MODEL:-${OLLAMA_MODEL_BASE:-gemma4:26b}}"
ADAPTER_DIR="${ADAPTER_DIR:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama is not installed." >&2
  exit 1
fi

TMP_DIR="$ROOT/artifacts/ollama"
mkdir -p "$TMP_DIR"

cat > "$TMP_DIR/Modelfile" <<EOF2
FROM $BASE_MODEL
PARAMETER temperature 1
PARAMETER top_p 0.95
PARAMETER top_k 64
PARAMETER num_ctx 32768
SYSTEM """
You are Enterprise Reasoning Fabric. Use evidence and tools. Never invent tool results. Never claim a task completed without verified execution. Use structured output when requested.
"""
EOF2

if [[ -n "$ADAPTER_DIR" ]]; then
  printf 'ADAPTER %s\n' "$ADAPTER_DIR" >> "$TMP_DIR/Modelfile"
fi

ollama create "$MODEL_NAME" -f "$TMP_DIR/Modelfile"
ollama list
