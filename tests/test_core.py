import pytest
from pydantic import ValidationError

from ai_fabric.reward import score_decision
from ai_fabric.routing import reasoning_budget
from ai_fabric.schemas import DecisionResult
from tools.code_sandbox import build_docker_command, validate_code
from verifiers.policy import verify_policy


def test_decision_schema_accepts_valid_result():
    obj = DecisionResult.model_validate({
        "decision": "approve_with_conditions",
        "confidence": 0.86,
        "evidence_ids": ["ev-1", "ev-2"],
        "constraints": ["insurance must be valid"],
        "risks": ["insurance renewal pending"],
        "alternatives": ["reject", "approve"],
        "verification": {"status": "passed", "checks": ["policy", "evidence"]},
        "requires_human_review": False,
        "missing_information": [],
        "next_actions": ["request renewed certificate"],
    })
    assert obj.confidence == 0.86


def test_decision_schema_rejects_confidence_out_of_range():
    with pytest.raises(ValidationError):
        DecisionResult.model_validate({"decision": "x", "confidence": 1.4})


def test_reasoning_budget_scales_with_risk():
    assert reasoning_budget(10) == 1
    assert reasoning_budget(40) == 3
    assert reasoning_budget(70) == 5
    assert reasoning_budget(95) == 10


def test_policy_verifier_blocks_unsupported_high_confidence():
    result = verify_policy({
        "confidence": 0.95,
        "evidence_ids": ["ev-1"],
        "requires_human_review": False,
    })
    assert not result.passed
    assert any("confidence" in issue.lower() for issue in result.violations)


def test_reward_requires_valid_structured_decision():
    reward = score_decision(
        completion='{"decision":"approve","confidence":0.8,"evidence_ids":["ev-1"],"constraints":[],"risks":[],"alternatives":[],"verification":{"status":"passed","checks":[]},"requires_human_review":false,"missing_information":[],"next_actions":[]}',
        expected_decision="approve",
        available_evidence=["ev-1"],
    )
    assert reward > 0.75


def test_code_sandbox_has_no_network_by_default():
    cmd = build_docker_command("print('ok')")
    assert "--network" in cmd
    assert "none" in cmd
    assert "--memory" in cmd


def test_code_validation_rejects_host_escape_patterns():
    with pytest.raises(ValueError):
        validate_code("import os; os.system('curl https://example.com')")
