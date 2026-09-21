# Local Reasoning Fabric Architecture

```text
User/API
  |
  v
Supervisor / Router
  |
  +---- Research Agent ---- web search / file evidence
  |
  +---- Coding Agent ------ workspace / sandbox / tests
  |
  +---- Analysis Agent ---- Python sandbox / data checks
  |
  +---- Decision Agent ---- policy / evidence / risk
  |
  v
Reasoning Model (Gemma 4)
  |
  +---- candidate generation / planning
  +---- tool selection
  +---- critique / revision
  +---- structured result
  |
  v
Verification Fabric
  +---- schema validation
  +---- evidence validation
  +---- deterministic policy checks
  +---- executable code/test checks
  +---- candidate agreement
  |
  +---- PASS -> authorized execution path
  +---- UNCERTAIN -> more evidence / more compute / human review
  |
  v
Audit / Memory
  |
  v
Training Dataset Builder
  |
  +---- SFT (behavior + structured decision procedure)
  +---- RFT/rejection sampling (reward-filtered successful trajectories)
  +---- optional process reward / GRPO experiments on compatible text-only checkpoints
  |
  v
Evaluation Gates -> Canary -> Ollama deployment
```

## What is deliberately not reproduced
No private/proprietary OpenAI weights, hidden implementation details, private prompts, or private chain-of-thought are included. The package implements public, engineering-level equivalents: tools, planning, verification, structured outputs, multi-pass reasoning, code execution, research retrieval, tracing, evaluation, and iterative training.
