from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REQUIRED_ROLES = {"system", "user", "assistant"}
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA|OPENSSH|EC|PRIVATE) KEY-----"),
]


def validate(path: str) -> tuple[int, list[str]]:
    errors: list[str] = []
    seen_users: set[str] = set()
    rows = 0
    for line_no, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        rows += 1
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_no}: invalid JSON: {exc}")
            continue
        messages = item.get("messages")
        if not isinstance(messages, list) or len(messages) < 3:
            errors.append(f"line {line_no}: messages must contain system/user/assistant")
            continue
        roles = [m.get("role") for m in messages if isinstance(m, dict)]
        if not REQUIRED_ROLES.issubset(roles):
            errors.append(f"line {line_no}: missing required roles")
        for msg in messages:
            if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
                errors.append(f"line {line_no}: every message must have string content")
                break
        user_text = "\n".join(m["content"] for m in messages if m.get("role") == "user")
        key = re.sub(r"\s+", " ", user_text).strip().lower()
        if key in seen_users:
            errors.append(f"line {line_no}: duplicate user task")
        seen_users.add(key)
        blob = raw
        for pattern in SECRET_PATTERNS:
            if pattern.search(blob):
                errors.append(f"line {line_no}: possible secret detected")
                break
        assistant_text = "\n".join(m["content"] for m in messages if m.get("role") == "assistant")
        if "```private_thought" in assistant_text.lower() or "chain of thought" in assistant_text.lower():
            errors.append(f"line {line_no}: raw private reasoning must not be used as training data")
    return rows, errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    rows, errors = validate(args.input)
    print(f"rows={rows}")
    if errors:
        print(f"errors={len(errors)}")
        for error in errors[:100]:
            print(error)
        return 1
    print("dataset validation: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
