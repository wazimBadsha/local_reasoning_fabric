# Reproducibility checklist

1. Pin the deployment Ollama version.
2. Pin the exact Gemma 4 model tag/digest used for evaluation.
3. Record the exact Hugging Face base model revision used for SFT.
4. Save `training/requirements-resolved.txt` after the first successful training environment setup.
5. Record dataset commit/hash and train/validation/test split hashes.
6. Record LoRA configuration and training config.
7. Record final artifact SHA-256.
8. Benchmark the tuned model and baseline on the same frozen test suite.
9. Promote only the evaluated artifact.
