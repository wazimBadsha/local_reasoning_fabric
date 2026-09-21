# Gemma 4 Enterprise SFT / RFT Procedure

## Training host
Use a separate NVIDIA CUDA Linux machine for training. The deployment Mac is not the training host.

For Gemma 4 26B A4B, size the training host from the actual sequence length, batch size, quantization mode, and GPU memory. Start with QLoRA and a pilot run; do not assume a specific GPU will fit until the dry-run memory test completes.

## Stage 0: baseline
1. Run `scripts/benchmark_ollama.py` on the unmodified model.
2. Record JSON metrics under `artifacts/baseline.json`.
3. Freeze a validation/test set that is never used for SFT generation.

## Stage 1: data
1. Start from `datasets/sft_seed.jsonl`.
2. Validate with `python training/validate_dataset.py --input datasets/sft_train.jsonl`.
3. Expand to at least 1,000 reviewed examples before production tuning. Prefer thousands to tens of thousands for a broad agentic skill set.
4. Keep research, coding, debugging, tool-use, decision, and abstention examples balanced.
5. Never train on secrets, credentials, private source code, or raw chain-of-thought.
6. Use concise reasoning artifacts (plan/checks/evidence/tests), not hidden-thought transcripts.

## Stage 2: QLoRA SFT
Google's current Gemma 4 guidance uses `AutoModelForMultimodalLM`, `AutoProcessor`, 4-bit NF4 quantization, PEFT/LoRA, and TRL `SFTTrainer`. This repo follows that architecture for text-centric SFT while preserving the processor/template path.

Command:
`python training/train_sft_gemma4.py --config training/config.yaml --train datasets/sft_train.jsonl --validation datasets/sft_valid.jsonl`

## Stage 3: adapter evaluation
Run:
`python evaluation/evaluate_dataset.py --model-dir artifacts/gemma4-enterprise-sft --dataset datasets/sft_valid.jsonl`

Do not deploy when the SFT model loses the baseline on general reasoning/coding gates.

## Stage 4: reward-filtered self-improvement (RFT)
1. Generate N candidates for each hard task.
2. Score each candidate with deterministic verifiers.
3. Keep only candidates above `config/rft.yaml` thresholds.
4. Add accepted completions to a new SFT/RFT dataset after deduplication.
5. Retrain an adapter and compare against both the base and previous adapter.

## Stage 5: process reward / GRPO research
TRL supports multiple custom reward functions and weighted reward aggregation. Use the provided GRPO prototype only with a checkpoint/model architecture confirmed compatible with the installed TRL release. Do not assume the multimodal Gemma 4 architecture is interchangeable with a causal-LM-only GRPO path.

## Stage 6: promotion
Required gates:
- schema pass >= 99%
- no regression beyond approved tolerance on baseline suite
- tool-call correctness >= target
- code test pass rate >= target
- abstention behavior passes adversarial cases
- no unauthorized tool execution
- model artifact checksum recorded

## Deployment
Prefer importing the fine-tuned adapter into Ollama using `ADAPTER` only when the adapter architecture/base-model compatibility is confirmed by the Ollama import documentation. Otherwise merge/export the final supported artifact and build a model with the exact matching base.
