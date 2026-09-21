from __future__ import annotations


def verify_evidence(decision: dict, available_evidence: list[str]) -> dict:
    claimed = set(decision.get("evidence_ids", []))
    available = set(available_evidence)
    unsupported = sorted(claimed - available)
    return {
        "passed": not unsupported,
        "unsupported_evidence": unsupported,
        "score": 1.0 if not unsupported else max(0.0, 1.0 - 0.2 * len(unsupported)),
    }
