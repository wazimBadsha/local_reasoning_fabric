from __future__ import annotations

import json
import sqlite3
from pathlib import Path


class MemoryStore:
    def __init__(self, path: str = "./data/memory.sqlite"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT NOT NULL, outcome TEXT NOT NULL, score REAL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        self.conn.commit()

    def add(self, task: str, outcome: dict, score: float | None = None) -> None:
        self.conn.execute("INSERT INTO memories(task, outcome, score) VALUES (?, ?, ?)", (task, json.dumps(outcome, ensure_ascii=False), score))
        self.conn.commit()

    def recent(self, limit: int = 20) -> list[dict]:
        rows = self.conn.execute("SELECT task, outcome, score, created_at FROM memories ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"task": r[0], "outcome": json.loads(r[1]), "score": r[2], "created_at": r[3]} for r in rows]
