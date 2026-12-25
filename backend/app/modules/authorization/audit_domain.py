"""Authorization audit event domain model, redaction, and deny-sampling helpers (Task 010)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType
from typing import Any, Callable, Mapping, Optional

from app.modules.authorization.catalog import CATALOG_VERSION
from app.modules.authorization.domain import ResourceType
from app.modules.authorization.engine import PolicyDecision, normalize_utc_timestamp
from app.shared.errors import ValidationError

_SENSITIVE_KEY_MARKERS: tuple[str, ...] = (
    "token",
    "secret",
    "password",
    "passwd",
    "otp",
    "authorization",
    "cookie",
    "credential",
    "private_key",
    "api_key",
    "signature",
    "hash",
    "jwt",
    "session",
)


class AuthzAuditEventType(str, Enum):
    """Canonical authorization lifecycle and decision audit event categories."""

    ACCESS_ALLOWED = "access_allowed"
    ACCESS_DENIED = "access_denied"
    GRANT_CREATED = "grant_created"
    GRANT_REVOKED = "grant_revoked"
    BACKFILL_EXECUTED = "backfill_executed"
    POLICY_VERSION_BUMPED = "policy_version_bumped"


def _is_sensitive_key(key: str) -> bool:
    lowered = key.strip().lower()
    return any(marker in lowered for marker in _SENSITIVE_KEY_MARKERS)


def _sanitize_scalar(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return normalize_utc_timestamp(value).isoformat()
    text = str(value).strip()
    if text.lower().startswith("bearer "):
        return "[REDACTED]"
    return text[:200]


def redact_audit_metadata(raw: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """Strip secrets, bearer headers, and nested credentials from audit metadata."""
    if not raw:
        return {}
    sanitized: dict[str, Any] = {}
    for raw_key, raw_value in raw.items():
        key = str(raw_key).strip()[:64]
        if not key or raw_value is None:
            continue
        if _is_sensitive_key(key):
            sanitized[key] = "[REDACTED]"
        elif isinstance(raw_value, Mapping):
            sanitized[key] = redact_audit_metadata(raw_value)
        else:
            sanitized[key] = _sanitize_scalar(raw_value)
    return sanitized


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


@dataclass(frozen=True)
class AuthzAuditEvent:
    """Immutable, credential-redacted authorization audit trail event."""

    event_id: str
    event_type: AuthzAuditEventType
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    actor_user_id: Optional[str] = None
    target_user_id: Optional[str] = None
    permission: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    decision_outcome: Optional[str] = None
    decision_reason: Optional[str] = None
    scope_type: Optional[str] = None
    scope_id: Optional[str] = None
    correlation_id: Optional[str] = None
    matched_role: Optional[str] = None
    matched_grant_id: Optional[str] = None
    policy_version: Optional[int] = None
    catalog_version: str = CATALOG_VERSION
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        cleaned_id = str(self.event_id or "").strip()
        if not cleaned_id:
            raise ValidationError("AuthzAuditEvent requires a non-empty event_id")
        object.__setattr__(self, "event_id", cleaned_id)
        object.__setattr__(self, "occurred_at", normalize_utc_timestamp(self.occurred_at))
        for attr in (
            "actor_user_id",
            "target_user_id",
            "permission",
            "resource_type",
            "resource_id",
            "decision_outcome",
            "decision_reason",
            "scope_type",
            "scope_id",
            "correlation_id",
            "matched_role",
            "matched_grant_id",
        ):
            object.__setattr__(self, attr, _clean_optional(getattr(self, attr)))
        object.__setattr__(
            self,
            "metadata",
            MappingProxyType(redact_audit_metadata(self.metadata)),
        )

    @classmethod
    def from_decision(
        cls,
        decision: PolicyDecision,
        *,
        event_id: str,
        actor_user_id: Optional[str] = None,
        target_user_id: Optional[str] = None,
        resource_type: Optional[ResourceType] = None,
        resource_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        occurred_at: Optional[datetime] = None,
    ) -> AuthzAuditEvent:
        """Build a redacted audit record directly from a ``PolicyDecision``."""
        return cls(
            event_id=event_id,
            event_type=(
                AuthzAuditEventType.ACCESS_ALLOWED
                if decision.allowed
                else AuthzAuditEventType.ACCESS_DENIED
            ),
            occurred_at=occurred_at or datetime.now(timezone.utc),
            actor_user_id=actor_user_id or decision.principal_user_id,
            target_user_id=target_user_id,
            permission=decision.permission.value,
            resource_type=resource_type.value if resource_type is not None else None,
            resource_id=resource_id,
            decision_outcome="allow" if decision.allowed else "deny",
            decision_reason=decision.reason.value,
            scope_type=decision.scope.scope_type.value,
            scope_id=decision.scope.scope_id,
            correlation_id=correlation_id,
            matched_role=decision.matched_role.value if decision.matched_role else None,
            matched_grant_id=decision.matched_grant_id,
            policy_version=decision.policy_version,
            catalog_version=decision.catalog_version,
            metadata=metadata or {},
        )

    def to_record(self) -> dict[str, Any]:
        """Serialize to a repository-ready dictionary preserving redacted metadata."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "occurred_at": self.occurred_at,
            "actor_user_id": self.actor_user_id,
            "target_user_id": self.target_user_id,
            "permission": self.permission,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "decision_outcome": self.decision_outcome,
            "decision_reason": self.decision_reason,
            "scope_type": self.scope_type,
            "scope_id": self.scope_id,
            "correlation_id": self.correlation_id,
            "matched_role": self.matched_role,
            "matched_grant_id": self.matched_grant_id,
            "policy_version": self.policy_version,
            "catalog_version": self.catalog_version,
            "metadata": dict(self.metadata),
        }


class DenyAuditSampler:
    """
    Deterministic burst sampler for denied decisions to prevent audit log flooding.

    The first denied event for a ``(actor, permission, resource_id, reason)`` key in
    any sliding window is always emitted, followed by every ``emit_every_n`` duplicate.
    """

    def __init__(
        self,
        *,
        window_seconds: float = 60.0,
        emit_every_n: int = 10,
        max_keys: int = 4096,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if window_seconds <= 0:
            raise ValidationError("window_seconds must be positive")
        if emit_every_n < 1:
            raise ValidationError("emit_every_n must be at least 1")
        if max_keys < 1:
            raise ValidationError("max_keys must be at least 1")
        self._window_seconds = window_seconds
        self._emit_every_n = emit_every_n
        self._max_keys = max_keys
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str, str, str], tuple[float, int]] = {}

    def should_emit(self, event: AuthzAuditEvent) -> bool:
        """Return ``True`` when the event should be persisted to the audit store."""
        if event.event_type != AuthzAuditEventType.ACCESS_DENIED:
            return True

        key = (
            event.actor_user_id or "anonymous",
            event.permission or "unknown",
            event.resource_id or "*",
            event.decision_reason or "unknown",
        )
        now = self._clock()
        with self._lock:
            entry = self._buckets.get(key)
            if entry is None or (now - entry[0]) >= self._window_seconds:
                if len(self._buckets) >= self._max_keys:
                    oldest_key = min(self._buckets, key=lambda k: self._buckets[k][0])
                    self._buckets.pop(oldest_key, None)
                self._buckets[key] = (now, 1)
                return True

            window_start, seen_count = entry
            next_count = seen_count + 1
            self._buckets[key] = (window_start, next_count)
            return next_count % self._emit_every_n == 0
