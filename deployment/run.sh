#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

python3 -m venv .venv >/dev/null 2>&1 || true
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements-deploy.txt

export PYTHONPATH="$ROOT"
export OLLAMA_MODEL="${OLLAMA_MODEL:-enterprise-gemma4}"
export WORKSPACE_ROOT="${WORKSPACE_ROOT:-$ROOT/workspace}"

exec uvicorn ai_fabric.decision_api:app --host 127.0.0.1 --port "${PORT:-8000}"
