# Known failure modes and repairs

## SFT overfits domain behavior
Repair: LoRA/QLoRA, lower learning rate, fewer epochs, general-capability replay, immutable regression suite.

## Model hallucinates tool results
Repair: tool-result messages are generated only by the runtime; system prompt forbids fabrication; audit tool traces.

## Model claims tests passed when they did not run
Repair: shell_test returns an actual exit code; promotion checks use runtime evidence, not model text.

## Research answer uses stale knowledge
Repair: current-information tasks call web_search and web_fetch; record source URLs and retrieval time.

## Reward hacking in self-training
Repair: independent deterministic verifiers, diversity filtering, human spot checks, immutable holdout tests.

## Multi-pass reasoning increases latency
Repair: adaptive candidate budget based on task risk/complexity.

## Gemma 4 adapter cannot be imported directly into Ollama
Repair: use the compatibility-safe merge/export-to-GGUF path and test the final artifact on the exact deployment Ollama version.

## Tool calling and thinking parser regressions
Repair: pin/test the Ollama version used in production and include a smoke suite for thinking+tools, structured output, and multi-turn tool loops before rollout.
