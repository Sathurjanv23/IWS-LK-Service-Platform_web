"""Fail-safe authorization audit logger with correlation ID and deny burst sampling (Task 014)."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from app.infrastructure.observability.logging import (
    get_correlation_id,
    sanitize_correlation_id,
)
from app.modules.authorization import (
    CATALOG_VERSION,
    AuthorizationAuditRepository,
    AuthzAuditEvent,
    AuthzAuditEventType,
    DenyAuditSampler,
    PolicyDecision,
    ResourceType,
)

logger = logging.getLogger(__name__)


class AuthzAuditLogger:
    """
    Records authorization decisions and administrative grant mutations with
    redacted metadata and fail-safe persistence (storage errors never block callers).
    """

    def __init__(
        self,
        repository: Optional[AuthorizationAuditRepository] = None,
        *,
        sampler: Optional[DenyAuditSampler] = None,
    ) -> None:
        self._repository = repository
        self._sampler = sampler or DenyAuditSampler(window_seconds=60.0, emit_every_n=10)

    @staticmethod
    def _resolve_correlation_id(explicit: Optional[str]) -> Optional[str]:
        candidate = sanitize_correlation_id(explicit)
        if candidate is not None:
            return candidate
        ctx_cid = sanitize_correlation_id(get_correlation_id())
        return None if ctx_cid in (None, "-") else ctx_cid

    def log_decision(
        self,
        decision: PolicyDecision,
        *,
        actor_user_id: Optional[str] = None,
        target_user_id: Optional[str] = None,
        resource_type: Optional[ResourceType] = None,
        resource_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        audit_allows: bool = False,
    ) -> Optional[str]:
        """Log denied evaluations (sampled in bursts) and optionally allowed evaluations."""
        if decision.allowed and not audit_allows:
            return None

        event = AuthzAuditEvent.from_decision(
            decision,
            event_id=str(uuid.uuid4()),
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            correlation_id=self._resolve_correlation_id(correlation_id),
            metadata=metadata,
            occurred_at=datetime.now(timezone.utc),
        )
        if not self._sampler.should_emit(event):
            return None

        if self._repository is None:
            return None
        try:
            return self._repository.append_event(event.to_record())
        except Exception as exc:
            logger.warning("Failed to persist authorization audit event: %s", type(exc).__name__)
            return None

    def log_mutation(
        self,
        *,
        event_type: AuthzAuditEventType,
        actor_user_id: str,
        target_user_id: Optional[str] = None,
        permission: Optional[str] = None,
        decision_reason: Optional[str] = None,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
        matched_role: Optional[str] = None,
        matched_grant_id: Optional[str] = None,
        policy_version: Optional[int] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Optional[str]:
        """Always log administrative authorization mutations without burst sampling."""
        event = AuthzAuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            occurred_at=datetime.now(timezone.utc),
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            permission=permission,
            decision_outcome="mutation",
            decision_reason=decision_reason,
            scope_type=scope_type,
            scope_id=scope_id,
            correlation_id=self._resolve_correlation_id(correlation_id),
            matched_role=matched_role,
            matched_grant_id=matched_grant_id,
            policy_version=policy_version,
            catalog_version=CATALOG_VERSION,
            metadata=metadata or {},
        )
        if self._repository is None:
            return None
        try:
            return self._repository.append_event(event.to_record())
        except Exception as exc:
            logger.warning("Failed to persist authorization mutation event: %s", type(exc).__name__)
            return None
