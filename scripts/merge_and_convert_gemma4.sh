#!/usr/bin/env bash
set -euo pipefail

# TRAINING-HOST ONLY. Requires a CUDA/Linux training environment with enough CPU RAM.
# It assumes the SFT output is a PEFT adapter and the exact base model is available.

BASE_MODEL="${BASE_MODEL:-google/gemma-4-26B-A4B}"
ADAPTER_DIR="${ADAPTER_DIR:-artifacts/gemma4-enterprise-sft}"
MERGED_DIR="${MERGED_DIR:-artifacts/gemma4-enterprise-merged}"
GGUF_OUT="${GGUF_OUT:-artifacts/gemma4-enterprise-f16.gguf}"
LLAMA_CPP_DIR="${LLAMA_CPP_DIR:-$HOME/llama.cpp}"

python - <<PY
from transformers import AutoModelForMultimodalLM, AutoProcessor
from peft import PeftModel

base = "$BASE_MODEL"
adapter = "$ADAPTER_DIR"
out = "$MERGED_DIR"

model = AutoModelForMultimodalLM.from_pretrained(base, low_cpu_mem_usage=True)
peft_model = PeftModel.from_pretrained(model, adapter)
merged = peft_model.merge_and_unload()
merged.save_pretrained(out, safe_serialization=True, max_shard_size="2GB")
processor = AutoProcessor.from_pretrained("${BASE_MODEL}-it")
processor.save_pretrained(out)
print(f"merged model written to {out}")
PY

python "$LLAMA_CPP_DIR/convert_hf_to_gguf.py" "$MERGED_DIR" --outfile "$GGUF_OUT" --outtype f16
printf 'GGUF: %s\n' "$GGUF_OUT"
