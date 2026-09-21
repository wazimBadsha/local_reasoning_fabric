# Dataset Design

This repository includes `sft_seed.jsonl` as a **bootstrap curriculum**, not as a claim that a few dozen examples are sufficient to train a production agent.

For a production model, expand the corpus into thousands of high-quality examples across:

- complex software engineering and debugging;
- deep research and evidence reconciliation;
- Python/data analysis and numerical verification;
- tool selection and tool-call recovery;
- decision-making, risk and policy gates;
- correct abstention and requests for missing evidence;
- adversarial and ambiguous tasks;
- long-horizon multi-step tasks with intermediate artifacts;
- regression examples from real failed model runs.

Use human-reviewed or verifier-accepted data. Do not include secrets, credentials, proprietary chain-of-thought, or sensitive raw production data.

Recommended mixture for an initial 10k example corpus:

- 25% coding/debugging
- 20% research/evidence
- 15% data/code-interpreter
- 15% tool-use/agent control
- 15% decision/risk/policy
- 10% abstention/adversarial

Keep a fully isolated validation/test set and never generate it from the same prompt templates used for training.
