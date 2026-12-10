"""Fail-safe web-layer helper for writing redacted authentication audit events."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Mapping, Optional

from fastapi import Request

from app.infrastructure.database.repositories.audit_repository import MongoAuthAuditRepository
from app.modules.identity.audit_domain import (
    AuthAuditEventType,
    AuthAuditOutcome,
    AuthAuditService,
)

logger = logging.getLogger(__name__)


def extract_request_ip(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else None


def record_auth_event(
    *,
    db: Any,
    event_type: AuthAuditEventType,
    outcome: AuthAuditOutcome,
    request: Optional[Request] = None,
    user_id: Optional[str] = None,
    actor_role: str = "",
    session_id: Optional[str] = None,
    device_label: Optional[str] = None,
    ip_prefix: Optional[str] = None,
    email: Optional[str] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    now: Optional[datetime] = None,
) -> None:
    """Persist an authentication audit log entry without interrupting primary auth flows."""
    if db is None:
        return
    try:
        service = AuthAuditService(MongoAuthAuditRepository(db))
        service.log_event(
            event_type=event_type,
            outcome=outcome,
            user_id=user_id,
            actor_role=actor_role,
            session_id=session_id,
            user_agent=request.headers.get("user-agent") if request is not None else None,
            device_label=device_label,
            ip_address=extract_request_ip(request),
            ip_prefix=ip_prefix,
            email=email,
            metadata=metadata,
            now=now,
        )
    except Exception as exc:
        logger.warning("Failed to record auth audit event %s: %s", event_type.value, exc)
