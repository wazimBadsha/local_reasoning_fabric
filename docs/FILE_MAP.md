# File Map

`AGENTS.md` — complete sub-agent behavior contract.

`prompts/SUBAGENT_GEMMA4.md` — copy/paste system instruction for Gemma 4.

`ai_fabric/engine.py` — structured decision engine with adaptive multi-candidate verification.

`agent/supervisor.py` — long-running tool loop for research/coding/analysis.

`tools/registry.py` — tool schemas and dispatch.

`tools/code_sandbox.py` — Docker-isolated Python interpreter.

`tools/shell_test.py` — restricted coding test/build runner.

`tools/web_search.py` — native Ollama web search or Brave provider.

`tools/web_fetch.py` — source fetcher.

`verifiers/` — deterministic policy and evidence gates.

`memory/store.py` — SQLite episodic memory.

`datasets/sft_seed.jsonl` — bootstrap SFT curriculum.

`datasets/rft_tasks.jsonl` — reward-filtered self-improvement tasks.

`training/train_sft_gemma4.py` — Google-aligned Gemma 4 QLoRA SFT entry point.

`training/rft_generate.py` — candidate generation + deterministic reward filtering.

`training/rewards.py` — reusable reward functions for future process-reward/GRPO work.

`evaluation/` — benchmark and promotion gates.

`deployment/` — inference-only host configuration.

`scripts/merge_and_convert_gemma4.sh` — training-host adapter merge + GGUF conversion.
