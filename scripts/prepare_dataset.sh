#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_seed.jsonl
PYTHONPATH=. python training/build_splits.py --input datasets/sft_seed.jsonl --output-dir datasets
