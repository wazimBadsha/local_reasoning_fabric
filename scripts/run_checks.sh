#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHONPATH=. python -m compileall -q ai_fabric agent tools verifiers training evaluation tests
PYTHONPATH=. pytest -q
PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_seed.jsonl
