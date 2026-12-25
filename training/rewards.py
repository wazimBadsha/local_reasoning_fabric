from __future__ import annotations

import json


def _parse(completion: str):
    try:
        return json.loads(completion)
    except json.JSONDecodeError:
        return None


def format_reward(completions, **kwargs):
    rewards = []
    for completion in completions:
        text = completion[0]["content"] if isinstance(completion, list) else str(completion)
        obj = _parse(text)
        rewards.append(1.0 if isinstance(obj, dict) else 0.0)
    return rewards


def evidence_reward(completions, **kwargs):
    available = kwargs.get("available_evidence", [[] for _ in completions])
    rewards = []
    for completion, evidence in zip(completions, available):
        text = completion[0]["content"] if isinstance(completion, list) else str(completion)
        obj = _parse(text)
        if not isinstance(obj, dict):
            rewards.append(0.0)
            continue
        claimed = set(obj.get("evidence_ids", []))
        rewards.append(1.0 if claimed.issubset(set(evidence)) else 0.0)
    return rewards


def expected_decision_reward(completions, expected_decision=None, **kwargs):
    expected_decision = expected_decision or [None for _ in completions]
    rewards = []
    for completion, expected in zip(completions, expected_decision):
        text = completion[0]["content"] if isinstance(completion, list) else str(completion)
        obj = _parse(text)
        rewards.append(1.0 if isinstance(obj, dict) and (expected is None or obj.get("decision") == expected) else 0.0)
    return rewards
