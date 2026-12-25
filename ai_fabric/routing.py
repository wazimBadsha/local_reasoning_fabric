def reasoning_budget(risk: float, complexity: float | None = None) -> int:
    """Return candidate count for adaptive test-time compute.

    Risk is 0..100. Complexity, when supplied, is also 0..100 and nudges the tier upward.
    """
    score = risk if complexity is None else max(risk, complexity)
    if score < 20:
        return 1
    if score < 50:
        return 3
    if score < 80:
        return 5
    return 10


# Backward-compatible imports for callers that route all policy decisions through
# ai_fabric.routing.
from ai_fabric.egress import (  # noqa: E402
    ApprovalHook,
    AuditEmitter,
    EgressGate,
    EgressRequest,
    EgressResult,
    FlightRecorderAuditEmitter,
    GlobalKillSwitch,
    HMACAllowlist,
    HMACAllowlistVerifier,
    MinimumContextPolicy,
    PrivacyPolicy,
    RedactionResult,
    Redactor,
    RoutingPolicy,
)
