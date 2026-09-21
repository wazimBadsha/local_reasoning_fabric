#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

ollama --version
curl -fsS http://127.0.0.1:11434/api/version
printf '\n'
PYTHONPATH=. python scripts/verify_ollama_capabilities.py --model "${OLLAMA_MODEL:-enterprise-gemma4}"
