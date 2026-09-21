.PHONY: install test validate split api benchmark

install:
	python3 -m venv .venv
	. .venv/bin/activate && python -m pip install -U pip && python -m pip install -r requirements-deploy.txt

test:
	PYTHONPATH=. pytest -q

validate:
	PYTHONPATH=. python training/validate_dataset.py --input datasets/sft_seed.jsonl

split:
	PYTHONPATH=. python training/build_splits.py --input datasets/sft_seed.jsonl --output-dir datasets

api:
	PYTHONPATH=. uvicorn ai_fabric.decision_api:app --host 127.0.0.1 --port 8000

benchmark:
	PYTHONPATH=. python scripts/benchmark_ollama.py --model "$${OLLAMA_MODEL:-gemma4:26b}"
