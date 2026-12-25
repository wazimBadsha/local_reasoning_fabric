import hashlib
import json

from ai_fabric.egress import (
    EgressGate,
    EgressRequest,
    FlightRecorderAuditEmitter,
    GlobalKillSwitch,
    HMACAllowlist,
    MinimumContextPolicy,
    PrivacyPolicy,
    Redactor,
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
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    result = gate.route(escalation_request())
    assert not result.allowed
    assert result.reason == "kill_switch_active"
    assert any(event["event_type"] == "egress.failed" for event in emitted)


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
    assert unchanged.text == "[REDACTED]"
    assert unchanged.redactions == {"excluded_scope": 1}


def test_egress_blocks_excluded_scope_without_leaking_scoped_pii():
    emitted = []
    gate = EgressGate(
        allowlist=allowlist(),
        redactor=Redactor(PrivacyPolicy(excluded_scopes=("private-notes",))),
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    request = escalation_request(
        task="Summarize private-notes",
        context="Contact jane.private@example.test",
        payload={"memo": "private-notes include SSN 123-45-6789"},
        scope="private-notes",
    )

    result = gate.route(request)

    assert not result.allowed
    assert result.route == "blocked"
    assert result.reason == "privacy_exclusion"
    assert result.payload == {}
    assert all(
        sensitive not in repr(event)
        for event in emitted
        for sensitive in ("private-notes", "jane.private@example.test", "123-45-6789")
    )
    assert any(
        event["event_type"] == "egress.redacted"
        and event["payload"]["fabric_event_type"] == "egress.privacy_exclusion"
        and event["payload"]["scope_excluded"]
        for event in emitted
    )
    assert any(
        event["event_type"] == "egress.failed"
        and event["payload"]["fabric_event_type"] == "egress.blocked"
        and event["payload"]["reason"] == "privacy_exclusion"
        for event in emitted
    )


def test_egress_blocks_payload_matching_privacy_exclusion_pattern():
    emitted = []
    gate = EgressGate(
        allowlist=allowlist(),
        redactor=Redactor(PrivacyPolicy(exclusion_patterns=(r"secret-project-\d+",))),
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    result = gate.route(escalation_request(
        context="Use the notes for secret-project-42",
        payload={"nested": ["restricted-token-value"]},
    ))

    assert not result.allowed
    assert result.route == "blocked"
    assert result.reason == "privacy_exclusion"
    assert result.payload == {}
    assert all("secret-project-42" not in repr(event) for event in emitted)
    exclusion_event = next(
        event
        for event in emitted
        if event["payload"]["fabric_event_type"] == "egress.privacy_exclusion"
    )
    assert exclusion_event["event_type"] == "egress.redacted"
    assert exclusion_event["payload"]["content_match_count"] == 1
    assert exclusion_event["payload"]["content_match_categories"] == {
        "privacy_exclusion_0": 1
    }


def test_egress_blocks_payload_that_contains_excluded_scope_name():
    emitted = []
    gate = EgressGate(
        allowlist=allowlist(),
        redactor=Redactor(PrivacyPolicy(excluded_scopes=("confidential-memory",))),
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    result = gate.route(escalation_request(
        context="Summarize confidential-memory records for contact alex@example.test"
    ))

    assert not result.allowed
    assert result.reason == "privacy_exclusion"
    assert result.payload == {}
    assert all(
        sensitive not in repr(event)
        for event in emitted
        for sensitive in ("confidential-memory", "alex@example.test")
    )
    exclusion_event = next(
        event
        for event in emitted
        if event["payload"]["fabric_event_type"] == "egress.privacy_exclusion"
    )
    assert exclusion_event["payload"]["content_match_categories"] == {
        "excluded_scope_content_0": 1
    }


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
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    gate.route(escalation_request())
    assert [event["sequence"] for event in emitted] == list(range(1, len(emitted) + 1))
    assert [event["event_type"] for event in emitted] == [
        "policy.decision",
        "policy.decision",
        "egress.redacted",
        "egress.response",
    ]
    assert [event["payload"]["fabric_event_type"] for event in emitted] == [
        "routing.decision",
        "egress.allowlist_check",
        "egress.redaction",
        "egress.allowed",
    ]
    previous_hash = None
    for event in emitted:
        assert event["producer"] == "local_reasoning_fabric"
        assert event["schema_version"] == "aibpe.event.v1"
        assert event["previous_hash"] == previous_hash
        assert len(event["content_hash"]) == 64
        hash_body = {
            key: event[key]
            for key in (
                "run_id",
                "sequence",
                "event_type",
                "payload",
                "producer",
                "schema_version",
                "previous_hash",
            )
        }
        expected_hash = hashlib.sha256(
            json.dumps(
                hash_body,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()
        assert event["content_hash"] == expected_hash
        previous_hash = event["content_hash"]


def test_audit_sequence_continues_for_repeated_events_in_the_same_run():
    emitted = []
    gate = EgressGate(
        allowlist=allowlist(),
        audit_emitter=FlightRecorderAuditEmitter(emitted.append),
    )
    gate.route(EgressRequest(run_id="shared-run", task="first"))
    gate.route(EgressRequest(run_id="shared-run", task="second"))

    assert [event["sequence"] for event in emitted] == [1, 2]
    assert emitted[1]["previous_hash"] == emitted[0]["content_hash"]
