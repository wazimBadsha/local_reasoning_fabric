from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class DecisionRequest(BaseModel):
    task: str
    context: str = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    risk_score: float = Field(default=50, ge=0, le=100)
    max_candidates: int | None = Field(default=None, ge=1, le=32)
    require_verification: bool = True


class WorkProduct(BaseModel):
    task_type: str
    objective: str
    facts: list[str] = Field(default_factory=list)
    plan: list[str] = Field(default_factory=list)
    tool_plan: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    final: str
    confidence: float = Field(ge=0, le=1)
    needs_human: bool


class VerificationResult(BaseModel):
    status: Literal["passed", "failed", "uncertain"]
    checks: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    score: float = Field(default=0, ge=0, le=1)


class DecisionResult(BaseModel):
    decision: str
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    verification: VerificationResult
    requires_human_review: bool
    missing_information: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)


class AgentTrace(BaseModel):
    run_id: str
    task: str
    model: str
    iterations: int
    tool_calls: int
    verified: bool
    final: DecisionResult | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)
