from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from tools.code_sandbox import run_code
from tools.fs_agent import Workspace
from tools.web_search import search_web
from tools.shell_test import run_test_command
from tools.pdf_extract import extract_pdf
from memory.tool import MemoryTool


class ToolRegistry:
    def __init__(self, workspace_root: str = "./workspace"):
        self.workspace = Workspace(workspace_root)
        self.memory = MemoryTool()
        self._tools: dict[str, Callable[..., Any]] = {
            "code_execute": self._code_execute,
            "workspace_read": self._workspace_read,
            "workspace_write": self._workspace_write,
            "web_search": self._web_search,
            "shell_test": self._shell_test,
            "pdf_extract": self._pdf_extract,
            "memory_recent": self._memory_recent,
        }

    def schemas(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {"name": "code_execute", "description": "Run Python code in an isolated no-network sandbox.", "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}}},
            {"type": "function", "function": {"name": "workspace_read", "description": "Read a UTF-8 file inside the authorized workspace.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {"name": "workspace_write", "description": "Write a UTF-8 file inside the authorized workspace.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
            {"type": "function", "function": {"name": "web_search", "description": "Search the web for current external information. Requires provider credentials.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 10}}, "required": ["query"]}}},
            {"type": "function", "function": {"name": "shell_test", "description": "Run an allow-listed test/build command inside the authorized workspace with network disabled.", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
            {"type": "function", "function": {"name": "pdf_extract", "description": "Extract text from a local PDF for evidence gathering. Read-only.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_pages": {"type": "integer", "minimum": 1, "maximum": 50}}, "required": ["path"]}}},
            {"type": "function", "function": {"name": "memory_recent", "description": "Retrieve recent approved task outcomes from local episodic memory.", "parameters": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}}}}},
        ]

    def call(self, name: str, args: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise ValueError(f"Unknown tool: {name}")
        return self._tools[name](**args)

    def _code_execute(self, code: str) -> dict:
        return run_code(code)

    def _workspace_read(self, path: str) -> dict:
        return {"path": path, "content": self.workspace.read(path)}

    def _workspace_write(self, path: str, content: str) -> dict:
        self.workspace.write(path, content)
        return {"path": path, "written": True}

    def _web_search(self, query: str, count: int = 5) -> dict:
        return {"results": search_web(query, count)}

    def _shell_test(self, command: str) -> dict:
        return run_test_command(command, str(self.workspace.root))

    def _pdf_extract(self, path: str, max_pages: int = 50) -> dict:
        target = self.workspace.resolve(path)
        return extract_pdf(str(target), max_pages=max_pages)

    def _memory_recent(self, limit: int = 10) -> dict:
        return {"memories": self.memory.recent(limit)}
