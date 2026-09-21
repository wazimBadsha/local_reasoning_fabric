from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PolicyCheck:
    passed: bool
    violations: list[str]


def verify_policy(decision: dict) -> PolicyCheck:
    violations: list[str] = []
    evidence = decision.get("evidence_ids", [])
    confidence = float(decision.get("confidence", 0))
    review = bool(decision.get("requires_human_review", True))

    if not evidence:
        violations.append("No evidence supplied.")
    if confidence > 0.90 and len(evidence) < 2:
        violations.append("Confidence above 0.90 requires at least two evidence items.")
    if decision.get("verification", {}).get("status") == "failed":
        violations.append("Decision carries a failed verification status.")
    if confidence < 0.70 and not review:
        violations.append("Low-confidence decisions require human review.")

    return PolicyCheck(passed=not violations, violations=violations)
