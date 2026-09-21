from __future__ import annotations

import json
import uuid
from collections import Counter

from ai_fabric.routing import reasoning_budget
from ai_fabric.schemas import AgentTrace, DecisionRequest, DecisionResult
from tools.ollama_client import OllamaClient
from verifiers.evidence import verify_evidence
from verifiers.policy import verify_policy


SYSTEM_PROMPT = """You are a local enterprise reasoning agent.

Your job is to solve difficult tasks using evidence, tools, verification and structured planning.
Do not invent facts. Treat tool results and supplied evidence as authoritative for current state.
Separate recommendation from authorization: never claim an action was executed unless a tool actually executed it.
When evidence is insufficient, state what is missing and request more evidence or human review.

For complex software work, produce: objective, constraints, architecture, implementation plan, tests, verification, next actions.
For research, produce: question decomposition, source claims, evidence map, contradictions, synthesis, confidence.
For decision work, produce: alternatives, risks, evidence IDs, verification status, decision, confidence.

Return only the requested JSON schema when a schema is supplied."""


class ReasoningEngine:
    def __init__(self, model: str = "gemma4:26b", client: OllamaClient | None = None):
        self.model = model
        self.client = client or OllamaClient()

    def one_candidate(self, request: DecisionRequest) -> DecisionResult:
        schema = DecisionResult.model_json_schema()
        content = json.dumps({
            "task": request.task,
            "context": request.context,
            "evidence": request.evidence,
            "risk_score": request.risk_score,
            "instructions": "Solve, verify, and return the decision object.",
        }, ensure_ascii=False)
        result = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content},
            ],
            schema=schema,
            think=True,
            options={"temperature": 1.0, "top_p": 0.95, "top_k": 64},
        )
        return DecisionResult.model_validate_json(result["message"]["content"])

    def run(self, request: DecisionRequest) -> AgentTrace:
        run_id = str(uuid.uuid4())
        budget = request.max_candidates or reasoning_budget(request.risk_score)
        candidates: list[DecisionResult] = []
        events: list[dict] = []

        for i in range(budget):
            candidate = self.one_candidate(request)
            evidence_check = verify_evidence(candidate.model_dump(), [e.get("id", "") for e in request.evidence])
            policy_check = verify_policy(candidate.model_dump())
            candidate.verification.status = (
                "passed" if evidence_check["passed"] and policy_check.passed else "failed"
            )
            candidate.verification.violations = evidence_check["unsupported_evidence"] + policy_check.violations
            candidate.verification.score = (evidence_check["score"] + (1.0 if policy_check.passed else 0.0)) / 2
            candidate.requires_human_review = candidate.requires_human_review or not policy_check.passed
            candidates.append(candidate)
            events.append({
                "type": "candidate",
                "index": i + 1,
                "decision": candidate.decision,
                "verified": candidate.verification.status == "passed",
            })

        counts = Counter(c.decision for c in candidates)
        winner_decision, winner_count = counts.most_common(1)[0]
        winner = next(c for c in candidates if c.decision == winner_decision)
        agreement = winner_count / len(candidates)
        winner.confidence = min(winner.confidence, agreement)
        if agreement < 0.8 or winner.verification.status != "passed":
            winner.requires_human_review = True
        events.append({"type": "aggregation", "agreement": agreement, "candidates": len(candidates)})

        return AgentTrace(
            run_id=run_id,
            task=request.task,
            model=self.model,
            iterations=len(candidates),
            tool_calls=0,
            verified=winner.verification.status == "passed" and not winner.requires_human_review,
            final=winner,
            events=events,
        )
