from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", default="datasets")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--valid", type=float, default=0.1)
    parser.add_argument("--test", type=float, default=0.1)
    args = parser.parse_args()

    rows = [json.loads(x) for x in Path(args.input).read_text(encoding="utf-8").splitlines() if x.strip()]
    random.Random(args.seed).shuffle(rows)
    n = len(rows)
    n_test = max(1, round(n * args.test))
    n_valid = max(1, round(n * args.valid))
    test = rows[:n_test]
    valid = rows[n_test:n_test + n_valid]
    train = rows[n_test + n_valid:]

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in [("sft_train.jsonl", train), ("sft_valid.jsonl", valid), ("sft_test.jsonl", test)]:
        (out / name).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in data) + "\n", encoding="utf-8")
        print(name, len(data))


if __name__ == "__main__":
    main()
