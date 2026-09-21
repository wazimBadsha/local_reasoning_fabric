from __future__ import annotations

from fastapi import FastAPI

from ai_fabric.engine import ReasoningEngine
from ai_fabric.schemas import DecisionRequest
from agent.supervisor import Supervisor

app = FastAPI(title="Local Reasoning Fabric", version="0.1.0")
engine = ReasoningEngine()
supervisor = Supervisor()


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model": engine.model}


@app.post("/v1/decide")
def decide(request: DecisionRequest):
    return engine.run(request)


@app.post("/v1/agent")
def agent(payload: dict):
    task = payload.get("task")
    if not isinstance(task, str) or not task.strip():
        return {"error": "task is required"}
    return supervisor.run(task, max_iterations=int(payload.get("max_iterations", 20)))
