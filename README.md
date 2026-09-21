# Local Reasoning Fabric — Gemma 4 Enterprise Agent

This package is designed for the user's split deployment model:

- **Training host:** CUDA Linux/NVIDIA. Runs QLoRA SFT, RFT data generation and evaluation.
- **Deployment host:** macOS + Ollama. Runs the trained/converted model and the local agent API. It does not need the training stack.

## What this package actually trains

The model is trained for stable *agent behavior*: decomposition, planning, evidence discipline, tool selection, structured work products, coding/test discipline, uncertainty and safe escalation.

It does **not** attempt to train private/proprietary OpenAI weights or reproduce hidden internal prompts/algorithms.

The system uses public equivalents of mechanisms useful for difficult reasoning workloads:

`thinking + tools + web research + Python sandbox + file workspace + multi-pass reasoning + verification + structured output + memory + SFT + reward-filtered self-improvement + evaluation gates`.

## Important: Ollama is not the trainer

Ollama is the inference/runtime layer. The actual Gemma 4 QLoRA training uses the Hugging Face/TRL/PEFT stack and Google's current Gemma 4 training path.

## Training host: exact procedure

### 0. Clone/copy this repository

```bash
git clone https://github.com/wazimBadsha/local_reasoning_fabric.git
cd local_reasoning_fabric
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements-train.txt
```

Make sure NVIDIA/CUDA and PyTorch see the GPU:

```bash
nvidia-smi
python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO CUDA')"
```

### 1. Authenticate to Hugging Face

Gemma access may require accepting the model license/terms and using a Hugging Face token.

```bash
huggingface-cli login
```

### 2. Validate the seed curriculum

```bash
PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_seed.jsonl
```

### 3. Expand the dataset

The included seed file is deliberately small and is a bootstrap curriculum. Do not call it a production training corpus.

Target at least ~1,000 reviewed examples for the first real SFT run and preferably several thousand for the broad agentic behavior described in this project. Keep validation/test data immutable.

A good initial distribution is:

```text
25% coding/debugging
20% research/evidence
15% data/code-interpreter
15% tool-use/agent control
15% decision/risk/policy
10% abstention/adversarial
```

### 4. Split the data

```bash
PYTHONPATH=. python training/build_splits.py \
  --input datasets/sft_train_source.jsonl \
  --output-dir datasets
```

Then validate each split.

### 5. Run the SFT pilot first

Use the small model first to confirm the entire pipeline:

```bash
PYTHONPATH=. python training/train_sft_gemma4.py \
  --config training/config-pilot.yaml \
  --train datasets/sft_train.jsonl \
  --validation datasets/sft_valid.jsonl
```

Only after the pilot is healthy run 26B A4B:

```bash
PYTHONPATH=. python training/train_sft_gemma4.py \
  --config training/config.yaml \
  --train datasets/sft_train.jsonl \
  --validation datasets/sft_valid.jsonl
```

### 6. Monitor training

```bash
tensorboard --logdir artifacts
```

### 7. Evaluate before any deployment

Build an immutable evaluation set and run the evaluation harness against both base and tuned checkpoints. At minimum verify schema compliance, coding tasks, research-grounding tasks, abstention, and regression on general reasoning.

## RFT self-improvement

Use reward-filtered candidate generation, not uncontrolled self-training:

```bash
PYTHONPATH=. python training/rft_generate.py \
  --input datasets/rft_tasks.jsonl \
  --output datasets/rft_candidates.jsonl \
  --model enterprise-gemma4 \
  --candidates 6 \
  --min-reward 0.85
```

Review/deduplicate the accepted data, mix it with human-reviewed seed data, and train the next adapter. Never let generated data become the only source of truth.

## Optional process-reward / GRPO research

Current TRL GRPO APIs support custom reward functions and multiple weighted rewards. However, current documentation describes the core GRPO model path around causal language models. Gemma 4 uses a multimodal conditional-generation architecture, so **do not assume the GRPO path below is directly compatible with Gemma 4 26B**. Use it as a research experiment on a confirmed-compatible checkpoint, or adapt it after verifying the exact TRL release/model integration.

The provided `training/rewards.py` contains reusable deterministic reward functions.

## Deployment host: exact procedure

This host only needs Ollama and the deployment/runtime dependencies.

### 1. Install/start Ollama

Install Ollama using the official macOS distribution, then verify:

```bash
ollama --version
curl http://127.0.0.1:11434/api/version
```

### 2. Pull a baseline

Start with the model that fits your machine:

```bash
ollama pull gemma4:12b
```

For a host with sufficient memory:

```bash
ollama pull gemma4:26b
```

### 3. Build the baseline custom model

```bash
BASE_MODEL=gemma4:26b bash scripts/deploy_ollama.sh enterprise-gemma4
```

The script accepts `BASE_MODEL=gemma4:12b` too.

### 4. Run the local API

```bash
OLLAMA_MODEL=enterprise-gemma4 ./deployment/run.sh
```

API:

```text
http://127.0.0.1:8000
```

### 5. Fine-tuned Gemma 4 promotion path

Do not assume a Gemma 4 Safetensors LoRA adapter can be directly imported into Ollama. Current Ollama import documentation lists Gemma 1/2 adapter support; the safe Gemma 4 release path is:

```text
QLoRA adapter
   -> merge into exact matching Gemma 4 base
   -> convert merged model to Gemma 4-compatible GGUF using current llama.cpp
   -> copy GGUF to deployment host
   -> ollama create from GGUF
   -> baseline vs tuned benchmark
   -> promote only after evaluation gate passes
```

On the training host:

```bash
export BASE_MODEL=google/gemma-4-26B-A4B
export ADAPTER_DIR=artifacts/gemma4-enterprise-sft
export MERGED_DIR=artifacts/gemma4-enterprise-merged
export GGUF_OUT=artifacts/gemma4-enterprise-f16.gguf
export LLAMA_CPP_DIR=$HOME/llama.cpp
bash scripts/merge_and_convert_gemma4.sh
```

Copy the generated GGUF to the deployment host.

Create `Modelfile`:

```text
FROM /absolute/path/gemma4-enterprise-f16.gguf
PARAMETER temperature 1
PARAMETER top_p 0.95
PARAMETER top_k 64
PARAMETER num_ctx 32768
SYSTEM """
You are Enterprise Reasoning Fabric. Use tools and evidence. Never fabricate results. Never claim unverified completion.
"""
```

Then:

```bash
ollama create enterprise-gemma4-sft -f Modelfile
ollama run enterprise-gemma4-sft
```

## Tooling runtime

The supervisor exposes:

- `web_search`
- `workspace_read`
- `workspace_write`
- `code_execute`
- `shell_test`

`code_execute` and `shell_test` run with network disabled by default and explicit CPU/memory/process limits.

For current web research, configure either the Ollama web-search API or Brave Search in `.env`.

## API examples

Decision endpoint:

```bash
curl -s http://127.0.0.1:8000/v1/decide \
  -H 'content-type: application/json' \
  -d '{
    "task":"Should ACME be approved?",
    "context":"Compliance valid; insurance expired.",
    "evidence":[
      {"id":"compliance-valid"},
      {"id":"insurance-expired"}
    ],
    "risk_score":80
  }' | python3 -m json.tool
```

Agent endpoint:

```bash
curl -s http://127.0.0.1:8000/v1/agent \
  -H 'content-type: application/json' \
  -d '{"task":"Inspect the repository, implement the requested feature, run tests, and report only verified results."}' \
  | python3 -m json.tool
```

## Production promotion gates

Do not promote only because loss improved. Require:

- schema pass >= 99%;
- no unacceptable regression versus the frozen base-model suite;
- coding task/test pass rate improves or stays within tolerance;
- research claims have source/evidence support;
- tool calls are valid and bounded;
- unauthorized actions are blocked;
- abstention works on missing-evidence cases;
- model/artifact checksums are recorded;
- canary/shadow validation passes.
