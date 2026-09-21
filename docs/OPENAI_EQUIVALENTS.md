# Public-equivalent mechanisms

This package intentionally models the **publicly documented behavior patterns**, not proprietary model internals.

| Capability pattern | Local implementation |
|---|---|
| Reasoning model | Gemma 4 thinking mode through Ollama |
| Tool calling | Ollama function/tool loop |
| Parallel tools | Supervisor can execute multiple returned tool calls |
| Web research | Ollama web-search API or Brave adapter |
| Code Interpreter | Docker-isolated Python executor |
| File analysis | Workspace read/write + evidence objects |
| Agent loop | Supervisor iteration with bounded tool calls |
| Deep research | Search -> evidence -> contradiction -> synthesis contract |
| Coding agent | Workspace inspection -> change -> tests -> verification contract |
| Structured outputs | Ollama JSON schema / Pydantic |
| Guardrails | Deterministic policy verifier |
| Verification | Evidence/policy/test checks |
| Memory | SQLite episodic store |
| Tracing | JSON event records in the agent trace |
| Test-time compute | Adaptive candidate count |
| Self-improvement | Reward-filtered RFT |
| SFT | QLoRA + TRL SFTTrainer |
| Process supervision | Structured plan/check/test artifacts rather than raw private CoT |

There is no claim that these reproduce private OpenAI weights, hidden prompts, or private implementation details of any OpenAI product/model.
