from ai_fabric.schemas import DecisionRequest, DecisionResult
from ai_fabric.engine import ReasoningEngine


class FakeClient:
    def chat(self, **kwargs):
        return {
            "message": {
                "content": '{"decision":"approve","confidence":0.8,"evidence_ids":["ev-1"],"constraints":[],"risks":[],"alternatives":[],"verification":{"status":"passed","checks":[],"violations":[],"score":1.0},"requires_human_review":false,"missing_information":[],"next_actions":[]}'
            }
        }


def test_engine_aggregates_candidates_and_verifies():
    engine = ReasoningEngine(client=FakeClient())
    result = engine.run(DecisionRequest(task="test", evidence=[{"id": "ev-1"}], max_candidates=3, risk_score=10))
    assert result.final is not None
    assert result.final.decision == "approve"
    assert result.iterations == 3
    assert result.verified
