#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_train.jsonl
PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_valid.jsonl

PYTHONPATH=. python training/train_sft_gemma4.py \
  --config "${TRAIN_CONFIG:-training/config.yaml}" \
  --train datasets/sft_train.jsonl \
  --validation datasets/sft_valid.jsonl
