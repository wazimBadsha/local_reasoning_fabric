# Deployment host: macOS + Ollama

This host is **inference/deployment only**. Do not install the training stack here.

## 1. Install Ollama
Use the official Ollama installer for macOS. Ollama serves its local API at `http://127.0.0.1:11434` and does not require authentication for local API access.

## 2. Pull the baseline model

Start with:

```bash
ollama pull gemma4:12b
```

For a host with sufficient memory, use:

```bash
ollama pull gemma4:26b
```

The official Ollama Gemma 4 catalog currently includes E2B, E4B, 12B, 26B-A4B and 31B variants. The 26B model is a MoE model with about 4B active parameters. 

## 3. Build the baseline enterprise model

```bash
OLLAMA_MODEL_BASE=gemma4:26b bash scripts/deploy_ollama.sh enterprise-gemma4
```

Or edit `BASE_MODEL` in the environment if using the 12B variant.

## 4. Run the API

```bash
env OLLAMA_MODEL=enterprise-gemma4 ./deployment/run.sh
```

The API listens on `127.0.0.1:8000` by default.

> [!WARNING]
> **Network Exposure & Security Notice**:
> The `/v1/agent` endpoint allows running agent workflows that can execute commands and write files inside the configured `WORKSPACE_ROOT`. Keep this API bound to `127.0.0.1`. Do not expose it to `0.0.0.0` or untrusted networks without placing an authentication layer (e.g., API gateway, TLS reverse proxy with mTLS or bearer token validation) in front of it.

## 5. Fine-tuned model import

Current Ollama import documentation lists Safetensors adapter support for Gemma 1/2, not Gemma 4. Do **not** blindly use `ADAPTER` with a Gemma 4 LoRA and assume it is supported. For Gemma 4, the safer release path is:

1. train the LoRA/QLoRA on the CUDA training host;
2. merge it into the exact matching Gemma 4 base when required;
3. convert the merged model to a Gemma 4-compatible GGUF using a current llama.cpp version that supports Gemma 4;
4. copy the GGUF to this deployment host;
5. create an Ollama model from the GGUF;
6. benchmark it against the baseline before promotion.

The repository's deployment scripts intentionally keep the base-model name configurable so the adapter/base identity is never implicit.
