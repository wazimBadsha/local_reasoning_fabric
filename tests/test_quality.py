import pytest

from evaluation.metrics import brier_score, majority_agreement
from evaluation.quality_gate import quality_gate


def test_majority_agreement():
    assert majority_agreement(["a", "a", "b"]) == 2 / 3


def test_brier_score():
    assert brier_score([0.9, 0.1], [1, 0]) == pytest.approx(0.01)


def test_quality_gate_rejects_regression():
    ok, issues = quality_gate(0.995, 0.90, 0.80)
    assert not ok
    assert issues
