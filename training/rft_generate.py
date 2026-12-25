from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai_fabric.reward import score_decision
from tools.ollama_client import OllamaClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="datasets/rft_tasks.jsonl")
    parser.add_argument("--output", default="datasets/rft_candidates.jsonl")
    parser.add_argument("--model", default="enterprise-gemma4")
    parser.add_argument("--candidates", type=int, default=6)
    parser.add_argument("--min-reward", type=float, default=0.85)
    args = parser.parse_args()

    client = OllamaClient()
    accepted = []
    for raw in Path(args.input).read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        task = json.loads(raw)
        for _ in range(args.candidates):
            response = client.chat(
                model=args.model,
                messages=[
                    {"role": "system", "content": "Return only the enterprise DecisionResult JSON. Do not include private reasoning."},
                    {"role": "user", "content": task["prompt"]},
                ],
                think=True,
                options={"temperature": 1.0, "top_p": 0.95, "top_k": 64},
            )
            text = response["message"]["content"]
            reward = score_decision(
                text,
                expected_decision=task.get("expected_decision"),
                available_evidence=task.get("available_evidence", []),
            )
            if reward >= args.min_reward:
                accepted.append({
                    "messages": [
                        {"role": "system", "content": "You are an enterprise reasoning engine. Return a verified structured decision."},
                        {"role": "user", "content": task["prompt"]},
                        {"role": "assistant", "content": text},
                    ],
                    "metadata": {"reward": reward, "source": "rft", "task_id": task.get("id")},
                })

    Path(args.output).write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in accepted) + ("\n" if accepted else ""),
        encoding="utf-8",
    )
    print(f"accepted={len(accepted)}")


if __name__ == "__main__":
    main()
