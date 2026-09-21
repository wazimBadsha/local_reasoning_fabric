from __future__ import annotations

import argparse
import json
import urllib.request


def post(payload: dict) -> dict:
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="enterprise-gemma4")
    args = parser.parse_args()

    schema = {
        "type": "object",
        "properties": {"answer": {"type": "integer"}},
        "required": ["answer"],
    }
    structured = post({
        "model": args.model,
        "messages": [{"role": "user", "content": "What is 2+2? Return JSON."}],
        "stream": False,
        "think": True,
        "format": schema,
    })
    print("structured_output=", structured.get("message", {}).get("content"))
    print("thinking_present=", bool(structured.get("message", {}).get("thinking")))

    tool = {
        "type": "function",
        "function": {
            "name": "echo_number",
            "description": "Echo a number",
            "parameters": {
                "type": "object",
                "properties": {"value": {"type": "integer"}},
                "required": ["value"],
            },
        },
    }
    tool_call = post({
        "model": args.model,
        "messages": [{"role": "user", "content": "Call echo_number with 7."}],
        "stream": False,
        "think": True,
        "tools": [tool],
    })
    print("tool_calls=", json.dumps(tool_call.get("message", {}).get("tool_calls", []), indent=2))
    print("OLLAMA CAPABILITY SMOKE COMPLETE")


if __name__ == "__main__":
    main()
