from __future__ import annotations

from memory.store import MemoryStore


class MemoryTool:
    def __init__(self, path: str = "./data/memory.sqlite"):
        self.store = MemoryStore(path)

    def recent(self, limit: int = 10) -> list[dict]:
        return self.store.recent(min(max(limit, 1), 50))
