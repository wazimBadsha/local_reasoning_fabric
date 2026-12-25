from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx
from pydantic import ValidationError

from ai_fabric.schemas import WorkProduct
from tools.ollama_client import OllamaClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="enterprise-gemma4")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output", default="artifacts/evaluation.json")
    args = parser.parse_args()

    client = OllamaClient()
    total = valid = 0
    rows = []
    for raw in Path(args.dataset).read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        item = json.loads(raw)
        user = next(m["content"] for m in item["messages"] if m["role"] == "user")
        total += 1
        try:
            response = client.chat(
                model=args.model,
                messages=[
                    {"role": "system", "content": "Return only the WorkProduct JSON."},
                    {"role": "user", "content": user},
                ],
                schema=WorkProduct.model_json_schema(),
                think=True,
                options={"temperature": 0.2, "top_p": 0.9, "top_k": 40},
            )
            WorkProduct.model_validate_json(response["message"]["content"])
            valid += 1
            rows.append({"valid": True})
        except (
            httpx.HTTPError,
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValidationError,
        ) as exc:
            rows.append({"valid": False, "error": str(exc)})
    result = {"total": total, "schema_pass": valid / total if total else 0, "rows": rows}
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"total": total, "schema_pass": result["schema_pass"]}, indent=2))


if __name__ == "__main__":
    main()
