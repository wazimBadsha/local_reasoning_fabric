from __future__ import annotations

import hashlib
import hmac
import json
import re
import threading
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar
from urllib.parse import urlparse


@dataclass(frozen=True)
class RoutingPolicy:
    escalation_threshold: float = 70.0
    force_escalation_for: tuple[str, ...] = ()
    local_only: bool = False


@dataclass(frozen=True)
class PrivacyPolicy:
    exclusion_patterns: tuple[str, ...] = ()
    excluded_scopes: tuple[str, ...] = ()


@dataclass(frozen=True)
class RedactionResult:
    text: str
    redactions: dict[str, int] = field(default_factory=dict)

    @property
    def redaction_count(self) -> int:
        return sum(self.redactions.values())

    def to_summary(self) -> dict[str, Any]:
        return {"count": self.redaction_count, "categories": dict(self.redactions)}


class Redactor:
    """Redact credentials and PII before a payload leaves the process."""

    DEFAULT_PATTERNS: ClassVar[dict[str, re.Pattern[str]]] = {
        "api_keys": re.compile(
            r"(?i)\b(?:api[_ -]?key|apikey|access[_ -]?key|secret[_ -]?key)\b\s*[:=]\s*[^\s,;]+"
        ),
        "bearer_tokens": re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"),
        "tokens": re.compile(
            r"(?i)\b(?:token|password|passwd|credential|client[_ -]?secret)\b\s*[:=]\s*[^\s,;]+"
        ),
        "emails": re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
        "phone_numbers": re.compile(r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}(?!\w)"),
        "ssns": re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
        "private_keys": re.compile(
            r"-----BEGIN(?: RSA| EC| OPENSSH)? PRIVATE KEY-----[\s\S]*?-----END(?: RSA| EC| OPENSSH)? PRIVATE KEY-----"
        ),
    }

    def __init__(self, privacy: PrivacyPolicy | None = None) -> None:
        self.privacy = privacy or PrivacyPolicy()
        self._exclusions = tuple(
            re.compile(pattern) for pattern in self.privacy.exclusion_patterns
        )

    def is_excluded(self, scope: str | None) -> bool:
        if scope is None:
            return False
        if scope in self.privacy.excluded_scopes:
            return True
        return any(pattern.search(scope) for pattern in self._exclusions)

    def exclusion_match_counts(self, text: str) -> dict[str, int]:
        counts = {
            f"privacy_exclusion_{index}": count
            for index, pattern in enumerate(self._exclusions)
            if (count := sum(1 for _ in pattern.finditer(text)))
        }
        for index, excluded_scope in enumerate(self.privacy.excluded_scopes):
            count = text.count(excluded_scope)
            if count:
                counts[f"excluded_scope_content_{index}"] = count
        return counts

    def redact(self, text: str, scope: str | None = None) -> RedactionResult:
        if not isinstance(text, str):
            text = str(text)
        if self.is_excluded(scope):
            return RedactionResult(text="[REDACTED]", redactions={"excluded_scope": 1})

        counts: dict[str, int] = {}
        result = text
        for category, pattern in self.DEFAULT_PATTERNS.items():
            result, count = pattern.subn("[REDACTED]", result)
            if count:
                counts[category] = count

        for index, pattern_text in enumerate(self.privacy.exclusion_patterns):
            # Privacy exclusion patterns remove matching text from outbound payloads.
            # Scope patterns are handled above; here patterns also act as data redactors.
            pattern = re.compile(pattern_text)
            result, count = pattern.subn("[REDACTED]", result)
            if count:
                counts[f"privacy_exclusion_{index}"] = count
        return RedactionResult(text=result, redactions=counts)

    def redact_text(self, text: str, scope: str | None = None) -> str:
        return self.redact(text, scope).text


@dataclass(frozen=True)
class MinimumContextPolicy:
    max_chars: int = 4000
    allowed_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class EgressRequest:
    run_id: str
    task: str
    context: str = ""
    payload: Mapping[str, Any] = field(default_factory=dict)
    risk_score: float = 0.0
    complexity: float = 0.0
    task_type: str = "general"
    provider: str | None = None
    endpoint: str | None = None
    force_escalation: bool = False
    requires_human_approval: bool = False
    scope: str | None = None


@dataclass(frozen=True)
class EgressResult:
    allowed: bool
    route: str
    reason: str
    payload: dict[str, Any] = field(default_factory=dict)
    redactions: dict[str, int] = field(default_factory=dict)
    approval: str = "not_required"
    event: dict[str, Any] | None = None


class HMACAllowlist:
    """Verify that a provider/endpoint pair is in an HMAC-signed allowlist."""

    def __init__(
        self,
        secret: str | bytes,
        allowlist: Iterable[str | Mapping[str, Any]] | Mapping[str, Any] | None = None,
        *,
        signatures: Mapping[str, str] | None = None,
    ) -> None:
        self.secret = secret.encode() if isinstance(secret, str) else secret
        self.entries: dict[tuple[str, str], str] = {}
        raw_allowlist = allowlist if allowlist is not None else ()

        if isinstance(raw_allowlist, Mapping):
            if "provider" in raw_allowlist or "endpoint" in raw_allowlist:
                raw_allowlist = [raw_allowlist]
            else:
                items: list[Mapping[str, Any]] = []
                for provider, value in raw_allowlist.items():
                    if isinstance(value, Mapping):
                        endpoint = str(value.get("endpoint", value.get("url", "")))
                        signature = value.get("signature")
                    else:
                        endpoint = str(value)
                        signature = None
                    items.append({"provider": provider, "endpoint": endpoint, "signature": signature})
                raw_allowlist = items

        for item in raw_allowlist:
            if isinstance(item, Mapping):
                provider = str(item.get("provider", item.get("name", "")))
                endpoint = str(item.get("endpoint", item.get("url", "")))
                signature = item.get("signature")
                if provider and endpoint and isinstance(signature, str):
                    self.entries[(provider, endpoint)] = signature
            elif isinstance(item, str):
                # A bare URL/provider string is never sufficient to establish an
                # authenticated allowlist entry.
                continue

        for key, signature in (signatures or {}).items():
            provider, endpoint = self._split_endpoint(key)
            self.entries[(provider, endpoint)] = str(signature)

    @staticmethod
    def _split_endpoint(value: str) -> tuple[str, str]:
        parsed = urlparse(value)
        if parsed.scheme or parsed.netloc:
            return parsed.netloc or parsed.hostname or "", value
        if "|" in value:
            provider, endpoint = value.split("|", 1)
            return provider, endpoint
        return "", value

    def sign(self, provider: str, endpoint: str) -> str:
        message = f"{provider}\n{endpoint}".encode()
        return hmac.new(self.secret, message, hashlib.sha256).hexdigest()

    def verify(self, provider: str, endpoint: str, signature: str | None = None) -> bool:
        expected = self.entries.get((provider, endpoint))
        if expected is None:
            return False
        supplied = signature if signature is not None else expected
        if not isinstance(supplied, str) or not supplied:
            return False
        canonical = self.sign(provider, endpoint)
        return hmac.compare_digest(supplied, expected) and hmac.compare_digest(supplied, canonical)

    def add(self, provider: str, endpoint: str, signature: str | None = None) -> str:
        signed = signature or self.sign(provider, endpoint)
        if not hmac.compare_digest(signed, self.sign(provider, endpoint)):
            raise ValueError("invalid HMAC signature")
        self.entries[(provider, endpoint)] = signed
        return signed


HMACAllowlistVerifier = HMACAllowlist
SignedAllowlistVerifier = HMACAllowlist


class GlobalKillSwitch:
    def __init__(self, active: bool = False) -> None:
        self._active = active
        self._lock = threading.RLock()

    def activate(self) -> None:
        with self._lock:
            self._active = True

    def deactivate(self) -> None:
        with self._lock:
            self._active = False

    def set_active(self, active: bool) -> None:
        with self._lock:
            self._active = bool(active)

    def is_active(self) -> bool:
        with self._lock:
            return self._active

    def is_enabled(self) -> bool:
        return not self.is_active()


ApprovalHook = Callable[[Mapping[str, Any]], bool]


class AuditEmitter:
    def emit(self, event: Mapping[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class FlightRecorderAuditEmitter(AuditEmitter):
    def __init__(self, sink: Callable[[Mapping[str, Any]], Any] | None = None) -> None:
        self.sink = sink

    def emit(self, event: Mapping[str, Any]) -> dict[str, Any]:
        normalized = dict(event)
        if self.sink is not None:
            self.sink(normalized)
        return normalized


class EgressGate:
    def __init__(
        self,
        *,
        routing_policy: RoutingPolicy | None = None,
        allowlist: HMACAllowlist,
        redactor: Redactor | None = None,
        minimum_context: MinimumContextPolicy | None = None,
        kill_switch: GlobalKillSwitch | None = None,
        approval_hook: ApprovalHook | None = None,
        audit_emitter: AuditEmitter | None = None,
    ) -> None:
        self.routing_policy = routing_policy or RoutingPolicy()
        self.allowlist = allowlist
        self.redactor = redactor or Redactor()
        self.minimum_context = minimum_context or MinimumContextPolicy()
        self.kill_switch = kill_switch or GlobalKillSwitch()
        self.approval_hook = approval_hook
        self.audit_emitter = audit_emitter or FlightRecorderAuditEmitter()
        self._event_lock = threading.RLock()
        self._event_sequences: dict[str, int] = {}
        self._event_hashes: dict[str, str] = {}

    def should_escalate(self, request: EgressRequest) -> tuple[bool, str]:
        if self.routing_policy.local_only:
            return False, "local_only_policy"
        if request.force_escalation:
            return True, "forced_escalation"
        if request.task_type in self.routing_policy.force_escalation_for:
            return True, "task_type_policy"
        score = max(request.risk_score, request.complexity)
        if score >= self.routing_policy.escalation_threshold:
            return True, "complexity_or_risk_threshold"
        return False, "local_default"

    def _minimize_payload(self, request: EgressRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "task": request.task,
            "context": request.context,
        }
        payload.update(dict(request.payload))

        if self.minimum_context.allowed_keys:
            payload = {
                key: value
                for key, value in payload.items()
                if key in self.minimum_context.allowed_keys
            }

        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
        if len(serialized) > self.minimum_context.max_chars:
            context = payload.get("context", "")
            if isinstance(context, str):
                payload["context"] = context[: max(0, self.minimum_context.max_chars)]
            payload = {"task": payload.get("task", ""), "context": payload.get("context", "")}
            serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
            if len(serialized) > self.minimum_context.max_chars:
                payload["context"] = payload["context"][: max(0, self.minimum_context.max_chars - len(payload["task"]) - 16)]
        return payload

    def _redact_value(self, value: Any, scope: str | None, counts: dict[str, int]) -> Any:
        if isinstance(value, str):
            result = self.redactor.redact(value, scope=scope)
            for category, count in result.redactions.items():
                counts[category] = counts.get(category, 0) + count
            return result.text
        if isinstance(value, Mapping):
            return {
                key: self._redact_value(nested, scope, counts)
                for key, nested in value.items()
            }
        if isinstance(value, list):
            return [self._redact_value(nested, scope, counts) for nested in value]
        if isinstance(value, tuple):
            return tuple(self._redact_value(nested, scope, counts) for nested in value)
        return value

    def _exclusion_matches(self, value: Any, matches: dict[str, int]) -> None:
        if isinstance(value, str):
            for category, count in self.redactor.exclusion_match_counts(value).items():
                matches[category] = matches.get(category, 0) + count
        elif isinstance(value, Mapping):
            for key, nested in value.items():
                if isinstance(key, str):
                    self._exclusion_matches(key, matches)
                self._exclusion_matches(nested, matches)
        elif isinstance(value, (list, tuple)):
            for nested in value:
                self._exclusion_matches(nested, matches)

    def _block_privacy_exclusion(
        self,
        request: EgressRequest,
        *,
        scope_excluded: bool,
        content_matches: Mapping[str, int],
    ) -> EgressResult:
        summary = {
            "scope_excluded": scope_excluded,
            "content_match_count": sum(content_matches.values()),
            "content_match_categories": dict(content_matches),
        }
        self._event(request, "egress.privacy_exclusion", summary)
        event = self._event(
            request,
            "egress.blocked",
            {"reason": "privacy_exclusion", **summary},
        )
        return EgressResult(
            allowed=False,
            route="blocked",
            reason="privacy_exclusion",
            approval="blocked",
            event=event,
        )

    def _event(
        self,
        request: EgressRequest,
        event_type: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        mapped_types = {
            "routing.decision": "policy.decision",
            "egress.allowlist_check": "policy.decision",
            "egress.privacy_exclusion": "egress.redacted",
            "egress.blocked": "egress.failed",
            "egress.redaction": "egress.redacted",
            "egress.approval": (
                "approval.granted"
                if payload.get("outcome") == "approved"
                else "approval.denied"
            ),
            "egress.allowed": "egress.response",
        }
        recorder_type = mapped_types[event_type]
        event_payload = {**payload, "fabric_event_type": event_type}

        with self._event_lock:
            sequence = self._event_sequences.get(request.run_id, 0) + 1
            previous_hash = self._event_hashes.get(request.run_id)
            event = {
                "run_id": request.run_id,
                "sequence": sequence,
                "event_type": recorder_type,
                "payload": event_payload,
                "producer": "local_reasoning_fabric",
                "event_id": str(uuid.uuid4()),
                "timestamp_ns": time.time_ns(),
                "schema_version": "aibpe.event.v1",
                "previous_hash": previous_hash,
            }
            hash_body = {
                "run_id": event["run_id"],
                "sequence": event["sequence"],
                "event_type": event["event_type"],
                "payload": event["payload"],
                "producer": event["producer"],
                "schema_version": event["schema_version"],
                "previous_hash": event["previous_hash"],
            }
            content_hash = hashlib.sha256(
                json.dumps(
                    hash_body,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()
            event["content_hash"] = content_hash
            emitted = self.audit_emitter.emit(dict(event))
            self._event_sequences[request.run_id] = sequence
            self._event_hashes[request.run_id] = content_hash
            return dict(emitted) if emitted is not None else event

    def route(self, request: EgressRequest) -> EgressResult:
        escalate, routing_reason = self.should_escalate(request)
        routing_event = self._event(
            request,
            "routing.decision",
            {"route": "outbound" if escalate else "local", "reason": routing_reason},
        )
        if not escalate:
            return EgressResult(
                allowed=False,
                route="local",
                reason=routing_reason,
                payload={"task": request.task, "context": request.context},
                event=routing_event,
            )

        if self.kill_switch.is_active():
            event = self._event(
                request,
                "egress.blocked",
                {"reason": "kill_switch_active", "provider": request.provider, "endpoint": request.endpoint},
            )
            return EgressResult(False, "blocked", "kill_switch_active", approval="blocked", event=event)

        if not request.provider or not request.endpoint:
            event = self._event(request, "egress.allowlist_check", {"allowed": False, "reason": "missing_destination"})
            self._event(request, "egress.blocked", {"reason": "missing_destination"})
            return EgressResult(False, "blocked", "missing_destination", approval="blocked", event=event)

        allowlisted = self.allowlist.verify(request.provider, request.endpoint)
        allowlist_event = self._event(
            request,
            "egress.allowlist_check",
            {"allowed": allowlisted, "provider": request.provider, "endpoint": request.endpoint},
        )
        if not allowlisted:
            event = self._event(request, "egress.blocked", {"reason": "allowlist_denied"})
            return EgressResult(False, "blocked", "allowlist_denied", event=event)

        payload = self._minimize_payload(request)
        scope_excluded = self.redactor.is_excluded(request.scope)
        content_matches: dict[str, int] = {}
        self._exclusion_matches(payload, content_matches)
        if scope_excluded or content_matches:
            return self._block_privacy_exclusion(
                request,
                scope_excluded=scope_excluded,
                content_matches=content_matches,
            )

        redacted_payload: dict[str, Any] = {}
        redaction_counts: dict[str, int] = {}
        for key, value in payload.items():
            redacted_payload[key] = self._redact_value(value, request.scope, redaction_counts)

        redaction_event = self._event(
            request,
            "egress.redaction",
            {"count": sum(redaction_counts.values()), "categories": redaction_counts},
        )

        approval = "not_required"
        if request.requires_human_approval or not allowlist_event["payload"].get("allowed", False):
            if self.approval_hook is None:
                approval = "denied_no_hook"
                event = self._event(request, "egress.approval", {"outcome": approval})
                return EgressResult(False, "blocked", "approval_required", redacted_payload, redaction_counts, approval, event)
            try:
                approved = bool(self.approval_hook({
                    "run_id": request.run_id,
                    "provider": request.provider,
                    "endpoint": request.endpoint,
                    "payload": redacted_payload,
                    "reason": routing_reason,
                }))
            except Exception as exc:  # noqa: BLE001
                approved = False
                approval_error = type(exc).__name__
            approval = "approved" if approved else "denied"
            approval_payload: dict[str, Any] = {"outcome": approval}
            if not approved and "approval_error" in locals():
                approval_payload["error"] = approval_error
            event = self._event(request, "egress.approval", approval_payload)
            if not approved:
                return EgressResult(False, "blocked", "approval_denied", redacted_payload, redaction_counts, approval, event)

        event = self._event(
            request,
            "egress.allowed",
            {
                "provider": request.provider,
                "endpoint": request.endpoint,
                "routing_reason": routing_reason,
                "approval": approval,
            },
        )
        return EgressResult(
            allowed=True,
            route="outbound",
            reason=routing_reason,
            payload=redacted_payload,
            redactions=redaction_counts,
            approval=approval,
            event=event,
        )
