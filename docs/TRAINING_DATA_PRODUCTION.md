# Production training-data construction

The 31 examples shipped with this repository are a **bootstrap curriculum** only.

For a real enterprise run, construct the data in five sources:

1. Human-authored gold tasks: highest-value internal workflows.
2. Public benchmark adapters: coding/debugging/reasoning datasets whose licenses permit your use.
3. Synthetic variants: generated from gold tasks to increase coverage, then verifier-filtered and human spot-checked.
4. Failure replay: anonymized production failures, corrections, and regressions.
5. Tool trajectories: successful tool-use sequences captured from the agent runtime, stripped of secrets and private reasoning.

Each training example should have provenance metadata outside the model message body:

```json
{
  "source": "human|benchmark|synthetic|failure|trajectory",
  "task_family": "coding|research|analysis|decision|tools",
  "verified": true,
  "review_status": "human|deterministic|mixed",
  "dataset_version": "v1"
}
```

Do not blindly train on model-generated reasoning traces. Prefer concise, verifiable artifacts such as plans, evidence maps, tests, and verified final outputs.
