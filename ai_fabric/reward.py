from __future__ import annotations

import json

from pydantic import ValidationError

from ai_fabric.schemas import DecisionResult


def score_decision(
    completion: str,
    expected_decision: str | None = None,
    available_evidence: list[str] | None = None,
) -> float:
    """Small deterministic reward used by both offline evaluation and GRPO demos."""
    available_evidence = available_evidence or []
    try:
        obj = DecisionResult.model_validate(json.loads(completion))
    except (json.JSONDecodeError, ValidationError):
        return 0.0

    score = 0.0
    if expected_decision is None or obj.decision.strip().lower() == expected_decision.strip().lower():
        score += 0.45
    evidence_ok = set(obj.evidence_ids).issubset(set(available_evidence))
    score += 0.20 if evidence_ok else 0.0
    score += 0.15 if obj.verification.status == "passed" else 0.05 if obj.verification.status == "uncertain" else 0.0
    score += 0.10 if 0.0 <= obj.confidence <= 1.0 else 0.0
    score += 0.10 if obj.missing_information or obj.next_actions or obj.risks is not None else 0.0
    return min(score, 1.0)
