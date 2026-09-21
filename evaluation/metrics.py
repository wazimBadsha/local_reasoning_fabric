from __future__ import annotations


def majority_agreement(decisions: list[str]) -> float:
    if not decisions:
        return 0.0
    counts: dict[str, int] = {}
    for d in decisions:
        counts[d] = counts.get(d, 0) + 1
    return max(counts.values()) / len(decisions)


def brier_score(probabilities: list[float], outcomes: list[int]) -> float:
    if len(probabilities) != len(outcomes) or not probabilities:
        raise ValueError("probabilities and outcomes must have the same non-zero length")
    return sum((p - y) ** 2 for p, y in zip(probabilities, outcomes)) / len(probabilities)
