from __future__ import annotations


def quality_gate(
    schema_pass: float,
    baseline_score: float,
    candidate_score: float,
    min_schema: float = 0.99,
    max_regression: float = 0.03,
) -> tuple[bool, list[str]]:
    issues: list[str] = []
    if schema_pass < min_schema:
        issues.append(f"schema_pass {schema_pass:.3f} < {min_schema:.3f}")
    if candidate_score < baseline_score - max_regression:
        issues.append("candidate regresses beyond allowed baseline tolerance")
    return not issues, issues
