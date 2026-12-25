"""Cross-repo event.v1.json egress contract tests.

Uses the sibling ``ai-runtime-flight-recorder/schemas/event.v1.json`` schema
directly when checked out in a multi-repo workspace (and asserts it stays in
sync with the pinned snapshot in ``tests/fixtures/event.v1.json``). In
single-repo CI it validates against the checked-in snapshot so contract drift
in ``EgressGate`` fails immediately.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from ai_fabric.egress import (
    EgressGate,
    EgressRequest,
    FlightRecorderAuditEmitter,
    GlobalKillSwitch,
    HMACAllowlist,
    PrivacyPolicy,
    Redactor,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_SCHEMA = REPO_ROOT / "tests" / "fixtures" / "event.v1.json"
SIBLING_SCHEMA = REPO_ROOT.parent / "ai-runtime-flight-recorder" / "schemas" / "event.v1.json"


def _load_validator() -> Draft202012Validator:
    fixture_schema = json.loads(FIXTURE_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(fixture_schema)

    if SIBLING_SCHEMA.exists():
        sibling_schema = json.loads(SIBLING_SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(sibling_schema)
        assert fixture_schema == sibling_schema, (
            "tests/fixtures/event.v1.json has drifted from "
            "ai-runtime-flight-recorder/schemas/event.v1.json"
        )
        return Draft202012Validator(sibling_schema)

    return Draft202012Validator(fixture_schema)


def _verify_chain(events: list[dict]) -> None:
    assert events, "expected at least one audit event"
    previous_hash: str | None = None
    for index, event in enumerate(events, start=1):
        assert event["sequence"] == index
        assert event["previous_hash"] == previous_hash
        body = {
            "run_id": event["run_id"],
            "sequence": event["sequence"],
            "event_type": event["event_type"],
            "payload": event["payload"],
            "producer": event["producer"],
            "schema_version": event["schema_version"],
            "previous_hash": event["previous_hash"],
        }
        expected = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        assert event["content_hash"] == expected
        previous_hash = expected


def _make_allowlist() -> HMACAllowlist:
    allowlist = HMACAllowlist("contract-test-secret")
    allowlist.add("approved-cloud", "https://api.approved.test/v1")
    return allowlist


def test_event_v1_six_egress_contract_scenarios() -> None:
    validator = _load_validator()

    scenarios = [
        {
            "name": "local_route",
            "gate_kwargs": {"allowlist": _make_allowlist()},
            "request": EgressRequest(run_id="c-1", task="local task", context="small"),
            "allowed": False,
            "route": "local",
            "reason": "local_default",
            "event_types": ["policy.decision"],
            "forbidden": (),
        },
        {
            "name": "kill_switch_block",
            "gate_kwargs": {
                "allowlist": _make_allowlist(),
                "kill_switch": GlobalKillSwitch(active=True),
            },
            "request": EgressRequest(
                run_id="c-2",
                task="escalate",
                risk_score=95,
                provider="approved-cloud",
                endpoint="https://api.approved.test/v1",
            ),
            "allowed": False,
            "route": "blocked",
            "reason": "kill_switch_active",
            "event_types": ["policy.decision", "egress.failed"],
            "forbidden": (),
        },
        {
            "name": "excluded_privacy_scope_block",
            "gate_kwargs": {
                "allowlist": _make_allowlist(),
                "redactor": Redactor(PrivacyPolicy(excluded_scopes=("private-vault",))),
            },
            "request": EgressRequest(
                run_id="c-3",
                task="summarize private-vault",
                context="email secret.user@example.test SSN 123-45-6789",
                risk_score=95,
                provider="approved-cloud",
                endpoint="https://api.approved.test/v1",
                scope="private-vault",
            ),
            "allowed": False,
            "route": "blocked",
            "reason": "privacy_exclusion",
            "event_types": ["policy.decision", "policy.decision", "egress.redacted", "egress.failed"],
            "forbidden": ("private-vault", "secret.user@example.test", "123-45-6789"),
        },
        {
            "name": "allowlist_deny",
            "gate_kwargs": {"allowlist": _make_allowlist()},
            "request": EgressRequest(
                run_id="c-4",
                task="escalate",
                risk_score=95,
                provider="untrusted-cloud",
                endpoint="https://evil.example.test/v1",
            ),
            "allowed": False,
            "route": "blocked",
            "reason": "allowlist_denied",
            "event_types": ["policy.decision", "policy.decision", "egress.failed"],
            "forbidden": (),
        },
        {
            "name": "approval_deny",
            "gate_kwargs": {
                "allowlist": _make_allowlist(),
                "approval_hook": lambda _details: False,
            },
            "request": EgressRequest(
                run_id="c-5",
                task="escalate sensitive",
                risk_score=95,
                provider="approved-cloud",
                endpoint="https://api.approved.test/v1",
                requires_human_approval=True,
            ),
            "allowed": False,
            "route": "blocked",
            "reason": "approval_denied",
            "event_types": ["policy.decision", "policy.decision", "egress.redacted", "approval.denied"],
            "forbidden": (),
        },
        {
            "name": "redacted_outbound_escalation",
            "gate_kwargs": {
                "allowlist": _make_allowlist(),
                "approval_hook": lambda _details: True,
            },
            "request": EgressRequest(
                run_id="c-6",
                task="Summarize note",
                context="Reach jane@example.com api_key=SUPERSECRET123 SSN 123-45-6789",
                risk_score=95,
                provider="approved-cloud",
                endpoint="https://api.approved.test/v1",
                requires_human_approval=True,
            ),
            "allowed": True,
            "route": "outbound",
            "reason": "complexity_or_risk_threshold",
            "event_types": [
                "policy.decision",
                "policy.decision",
                "egress.redacted",
                "approval.granted",
                "egress.response",
            ],
            "forbidden": ("SUPERSECRET123", "jane@example.com", "123-45-6789"),
        },
    ]

    for scenario in scenarios:
        emitted: list[dict] = []
        gate = EgressGate(
            audit_emitter=FlightRecorderAuditEmitter(emitted.append),
            **scenario["gate_kwargs"],
        )
        result = gate.route(scenario["request"])
        assert result.allowed is scenario["allowed"], scenario["name"]
        assert result.route == scenario["route"], scenario["name"]
        assert result.reason == scenario["reason"], scenario["name"]
        assert [e["event_type"] for e in emitted] == scenario["event_types"], scenario["name"]

        for event in emitted:
            validator.validate(event)
            serialized = json.dumps(event)
            for forbidden in scenario["forbidden"]:
                assert forbidden not in serialized, f"{scenario['name']} leaked {forbidden!r}"

        if scenario["allowed"]:
            payload_text = json.dumps(result.payload)
            for forbidden in scenario["forbidden"]:
                assert forbidden not in payload_text, f"{scenario['name']} payload leaked {forbidden!r}"

        _verify_chain(emitted)


def test_event_v1_fixture_includes_mcp_sync_events() -> None:
    fixture_schema = json.loads(FIXTURE_SCHEMA.read_text(encoding="utf-8"))
    required_mcp_events = {
        "mcp.sync.started",
        "mcp.sync.record",
        "mcp.sync.quarantined",
        "mcp.sync.completed",
    }
    fixture_enum = set(fixture_schema["properties"]["event_type"]["enum"])
    assert required_mcp_events <= fixture_enum
    if SIBLING_SCHEMA.exists():
        sibling_schema = json.loads(SIBLING_SCHEMA.read_text(encoding="utf-8"))
        assert required_mcp_events <= set(sibling_schema["properties"]["event_type"]["enum"])
        assert fixture_schema == sibling_schema


def test_missing_destination_and_no_approval_hook_emit_blocked_event() -> None:
    validator = _load_validator()

    missing_events: list[dict] = []
    missing_gate = EgressGate(
        allowlist=_make_allowlist(),
        audit_emitter=FlightRecorderAuditEmitter(missing_events.append),
    )
    missing = missing_gate.route(EgressRequest(run_id="c-missing", task="escalate", risk_score=95))
    assert not missing.allowed
    assert missing.reason == "missing_destination"
    assert missing.event is not None
    assert missing.event["event_type"] == "egress.failed"
    assert missing.event["payload"]["fabric_event_type"] == "egress.blocked"
    for event in missing_events:
        validator.validate(event)
    _verify_chain(missing_events)

    no_hook_events: list[dict] = []
    no_hook_gate = EgressGate(
        allowlist=_make_allowlist(),
        audit_emitter=FlightRecorderAuditEmitter(no_hook_events.append),
    )
    no_hook = no_hook_gate.route(
        EgressRequest(
            run_id="c-no-hook",
            task="escalate",
            risk_score=95,
            provider="approved-cloud",
            endpoint="https://api.approved.test/v1",
            requires_human_approval=True,
        )
    )
    assert not no_hook.allowed
    assert no_hook.reason == "approval_required"
    assert no_hook.event is not None
    assert no_hook.event["event_type"] == "egress.failed"
    assert no_hook.event["payload"]["fabric_event_type"] == "egress.blocked"
    assert [e["event_type"] for e in no_hook_events] == [
        "policy.decision",
        "policy.decision",
        "egress.redacted",
        "approval.denied",
        "egress.failed",
    ]
    for event in no_hook_events:
        validator.validate(event)
    _verify_chain(no_hook_events)
