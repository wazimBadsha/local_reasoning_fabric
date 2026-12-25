from ai_fabric.egress import (
    EgressGate,
    EgressRequest,
    GlobalKillSwitch,
    HMACAllowlist,
    MinimumContextPolicy,
    PrivacyPolicy,
    Redactor,
    RoutingPolicy,
)


def allowlist(secret="test-secret"):
    signed = HMACAllowlist(secret)
    endpoint = "https://api.approved.test/v1"
    signed.add("approved-cloud", endpoint)
    return signed


def escalation_request(**overrides):
    values = {
        "run_id": "run-123",
        "task": "Summarize this",
        "context": "Keep the result concise.",
        "risk_score": 90,
        "provider": "approved-cloud",
        "endpoint": "https://api.approved.test/v1",
    }
    values.update(overrides)
    return EgressRequest(**values)


def test_local_routing_is_the_default():
    gate = EgressGate(allowlist=allowlist())
    result = gate.route(EgressRequest(run_id="r1", task="simple", context="small"))
    assert result.route == "local"
    assert not result.allowed
    assert result.reason == "local_default"


def test_risk_or_complexity_triggers_escalation():
    gate = EgressGate(allowlist=allowlist())
    result = gate.route(escalation_request())
    assert result.route == "outbound"


def test_hmac_allowlist_passes_and_rejects_tamper_and_unknown():
    signed = allowlist()
    assert signed.verify("approved-cloud", "https://api.approved.test/v1")
    assert not signed.verify("approved-cloud", "https://evil.test/v1")
    assert not signed.verify("approved-cloud", "https://api.approved.test/v1", "tampered")


def test_missing_allowlist_signature_fails_closed():
    unsigned = HMACAllowlist("test-secret", [{
        "provider": "approved-cloud",
        "endpoint": "https://api.approved.test/v1",
    }])
    assert not unsigned.verify("approved-cloud", "https://api.approved.test/v1")


def test_kill_switch_blocks_before_allowlist_or_redaction():
    emitted = []
    kill_switch = GlobalKillSwitch(active=True)
    gate = EgressGate(
        allowlist=allowlist(),
        kill_switch=kill_switch,
        audit_emitter=__import__("ai_fabric.egress", fromlist=["FlightRecorderAuditEmitter"]).FlightRecorderAuditEmitter(emitted.append),
    )
    result = gate.route(escalation_request())
    assert not result.allowed
    assert result.reason == "kill_switch_active"
    assert any(event["event_type"] == "egress.blocked" for event in emitted)


def test_pii_and_secret_redaction():
    redactor = Redactor()
    text = (
        "Email jane@example.com, SSN 123-45-6789, phone 555-123-4567, "
        "token=abc123 and bearer secret-token"
    )
    result = redactor.redact(text)
    assert "[REDACTED]" in result.text
    assert "jane@example.com" not in result.text
    assert "123-45-6789" not in result.text
    assert "555-123-4567" not in result.text
    assert result.redaction_count >= 4


def test_private_key_redaction():
    text = "-----BEGIN PRIVATE KEY-----secret-key-material-----END PRIVATE KEY-----"
    assert "[REDACTED]" in Redactor().redact(text).text


def test_privacy_exclusion_patterns_and_scopes():
    redactor = Redactor(PrivacyPolicy(
        exclusion_patterns=(r"\bsecret-project-\d+\b",),
        excluded_scopes=("internal-memory",),
    ))
    assert redactor.redact("work on secret-project-42").text == "work on [REDACTED]"
    unchanged = redactor.redact("jane@example.com", scope="internal-memory")
    assert unchanged.text == "jane@example.com"
    assert unchanged.redactions == {}


def test_minimum_context_filters_and_truncates_payload():
    gate = EgressGate(
        allowlist=allowlist(),
        minimum_context=MinimumContextPolicy(max_chars=180, allowed_keys=("task", "context")),
    )
    request = escalation_request(
        context="x" * 1000,
        payload={"memory": "do not send", "task": "replacement"},
    )
    result = gate.route(request)
    assert result.allowed
    assert "memory" not in result.payload
    assert len(result.payload["context"]) <= 164


def test_approval_hook_approval_and_denial():
    gate = EgressGate(
        allowlist=allowlist(),
        approval_hook=lambda details: details["payload"]["task"] == "Summarize this",
    )
    approved = gate.route(escalation_request(requires_human_approval=True))
    assert approved.allowed
    assert approved.approval == "approved"

    gate = EgressGate(
        allowlist=allowlist(),
        approval_hook=lambda details: False,
    )
    denied = gate.route(escalation_request(requires_human_approval=True))
    assert not denied.allowed
    assert denied.approval == "denied"
    assert denied.reason == "approval_denied"


def test_missing_approval_hook_blocks_sensitive_escalation():
    gate = EgressGate(allowlist=allowlist())
    result = gate.route(escalation_request(requires_human_approval=True))
    assert not result.allowed
    assert result.reason == "approval_required"


def test_audit_events_use_event_v1_shape_and_record_decisions():
    emitted = []
    gate = EgressGate(
        allowlist=allowlist(),
        audit_emitter=__import__("ai_fabric.egress", fromlist=["FlightRecorderAuditEmitter"]).FlightRecorderAuditEmitter(emitted.append),
    )
    gate.route(escalation_request())
    types = {event["event_type"] for event in emitted}
    assert "routing.decision" in types
    assert "egress.allowlist_check" in types
    assert "egress.redaction" in types
    assert "egress.allowed" in types
    assert all(event["schema"] == "event.v1" for event in emitted)
