from __future__ import annotations

import json
import uuid
from typing import Any

from ai_fabric.schemas import AgentTrace
from tools.ollama_client import OllamaClient
from tools.registry import ToolRegistry


SUPERVISOR_SYSTEM = """You are the supervisor of a local enterprise research/coding/decision agent.

Use tools when necessary. You may iterate through multiple tool calls before responding.
For current information use web_search. For calculations and executable checks use code_execute.
For coding tasks inspect and modify only the authorized workspace.
Never claim a tool result that you did not receive.
Never claim code passed tests unless tests actually ran.
When the task is complete, return a concise work-product summary with facts, actions, artifacts, tests, risks and confidence.
"""


class Supervisor:
    def __init__(self, model: str = "enterprise-gemma4", workspace_root: str = "./workspace"):
        self.model = model
        self.client = OllamaClient()
        self.tools = ToolRegistry(workspace_root)

    def run(self, user_task: str, max_iterations: int = 20) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SUPERVISOR_SYSTEM},
            {"role": "user", "content": user_task},
        ]
        events: list[dict[str, Any]] = []
        tool_calls = 0

        for iteration in range(max_iterations):
            response = self.client.chat(
                model=self.model,
                messages=messages,
                think=True,
                tools=self.tools.schemas(),
                options={"temperature": 1.0, "top_p": 0.95, "top_k": 64},
            )
            msg = response.get("message", {})
            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": msg.get("content", ""),
            }
            if msg.get("tool_calls"):
                assistant_message["tool_calls"] = msg["tool_calls"]
            messages.append(assistant_message)

            calls = msg.get("tool_calls") or []
            if not calls:
                events.append({"type": "final", "iteration": iteration + 1})
                return {
                    "run_id": run_id,
                    "model": self.model,
                    "iterations": iteration + 1,
                    "tool_calls": tool_calls,
                    "content": msg.get("content", ""),
                    "events": events,
                }

            for call in calls:
                fn = call.get("function", {})
                name = fn.get("name")
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args)
                result = self.tools.call(name, args)
                tool_calls += 1
                messages.append({
                    "role": "tool",
                    "tool_name": name,
                    "content": json.dumps(result, ensure_ascii=False),
                })
                events.append({"type": "tool", "name": name, "iteration": iteration + 1})

        raise RuntimeError("Agent exceeded max_iterations without reaching a final answer")
