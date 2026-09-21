from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from tools.ollama_client import OllamaClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--output", default="artifacts/baseline.json")
    args = parser.parse_args()
    tasks = [
        "Design a production-ready architecture for a multi-tenant SaaS API with audit logging, RBAC, PostgreSQL, Redis, async jobs, and zero-downtime deployment. Return a concise plan and test strategy.",
        "A Python service intermittently returns stale values after a Redis cache invalidation. Propose a debugging plan and a minimal regression test.",
        "Research whether a dependency should be upgraded when its major version changes. State what evidence would be required before deciding.",
    ]
    client = OllamaClient()
    results = []
    for task in tasks:
        started = time.perf_counter()
        response = client.chat(
            model=args.model,
            messages=[{"role": "user", "content": task}],
            think=True,
            options={"temperature": 1.0, "top_p": 0.95, "top_k": 64},
        )
        elapsed = time.perf_counter() - started
        results.append({"task": task, "seconds": elapsed, "response": response["message"]})
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
