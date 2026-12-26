"""Pure organization audit event model, actor/scope redaction helpers, and audit repository protocol."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Protocol, runtime_checkable

from app.shared.errors import ValidationError
from app.shared.pagination import PageRequest, PageResult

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
    "pepper",
)

_EMAIL_KEY_MARKERS: tuple[str, ...] = ("email", "invited_email", "contact_email", "recipient")
_EMAIL_INLINE_RE = re.compile(r"([A-Za-z0-9._%+-])([A-Za-z0-9._%+-]*)(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def mask_email_for_audit(email: str) -> str:
    """Mask local-part characters so audit logs preserve domain debugging without PII leaks."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "[REDACTED]"
    local, domain = cleaned.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    else:
        masked_local = f"{local[0]}***"
    return f"{masked_local}@{domain.lower()}"


def _redact_inline_text(text: str) -> str:
    lowered = text.lower()
    if lowered.startswith("bearer ") or lowered.startswith("eyj"):
        return "[REDACTED]"
    masked = _EMAIL_INLINE_RE.sub(lambda m: f"{m.group(1)}***{m.group(3).lower()}", text)
    return masked[:200]


def redact_org_audit_metadata(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    """Strip invite secrets, tokens, bearer strings, and raw email PII from org audit metadata."""
    if not raw:
        return {}
    sanitized: dict[str, Any] = {}
    for raw_key, raw_value in raw.items():
        key = str(raw_key).strip()[:64]
        if not key or raw_value is None:
            continue
        lowered_key = key.lower()
        if any(marker in lowered_key for marker in _SENSITIVE_KEY_MARKERS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(raw_value, Mapping):
            sanitized[key] = redact_org_audit_metadata(raw_value)
        elif any(marker in lowered_key for marker in _EMAIL_KEY_MARKERS):
            sanitized[key] = mask_email_for_audit(str(raw_value))
        elif isinstance(raw_value, (bool, int, float)):
            sanitized[key] = raw_value
        elif isinstance(raw_value, Enum):
            sanitized[key] = raw_value.value
        elif isinstance(raw_value, datetime):
            sanitized[key] = _utc(raw_value).isoformat()
        else:
            sanitized[key] = _redact_inline_text(str(raw_value).strip())
    return sanitized


class OrgAuditEventType(str, Enum):
    """Canonical tenant lifecycle, membership, invitation, switch, and oversight audit events."""

    TENANT_CREATED = "tenant_created"
    ORGANIZATION_UPDATED = "organization_updated"
    SETTINGS_UPDATED = "settings_updated"
    ORGANIZATION_SUSPENDED = "organization_suspended"
    ORGANIZATION_REACTIVATED = "organization_reactivated"
    ORGANIZATION_ARCHIVED = "organization_archived"
    DELETION_REQUESTED = "deletion_requested"
    OWNERSHIP_TRANSFERRED = "ownership_transferred"
    MEMBER_JOINED = "member_joined"
    MEMBER_ROLE_CHANGED = "member_role_changed"
    MEMBER_REMOVED = "member_removed"
    MEMBER_LEFT = "member_left"
    INVITE_CREATED = "invite_created"
    INVITE_RESENT = "invite_resent"
    INVITE_ACCEPTED = "invite_accepted"
    INVITE_REJECTED = "invite_rejected"
    INVITE_REVOKED = "invite_revoked"
    TENANT_CONTEXT_SWITCHED = "tenant_context_switched"
    TENANT_CONTEXT_DENIED = "tenant_context_denied"
    SUPPORT_ACCESS_GRANTED = "support_access_granted"
    DATA_EXPORT_GENERATED = "data_export_generated"


@dataclass(frozen=True)
class OrgAuditEvent:
    """Immutable tenant-scoped audit record with strict secret and PII redaction."""

    event_id: str
    organization_id: str
    event_type: OrgAuditEventType
    actor_user_id: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    target_user_id: str | None = None
    target_resource_id: str | None = None
    scope_source: str = "verified_membership"
    correlation_id: str | None = None
    support_reason: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for field_name in ("event_id", "organization_id", "actor_user_id"):
            val = str(getattr(self, field_name) or "").strip()
            if not val:
                raise ValidationError(f"OrgAuditEvent requires non-empty '{field_name}'")
            object.__setattr__(self, field_name, val)
        if not isinstance(self.event_type, OrgAuditEventType):
            object.__setattr__(self, "event_type", OrgAuditEventType(str(self.event_type).strip().lower()))
        object.__setattr__(self, "occurred_at", _utc(self.occurred_at))
        for opt_field in ("target_user_id", "target_resource_id", "correlation_id", "support_reason"):
            val = getattr(self, opt_field)
            cleaned = str(val).strip()[:240] if val is not None else ""
            object.__setattr__(self, opt_field, cleaned or None)
        cleaned_scope = str(self.scope_source or "verified_membership").strip()[:64] or "verified_membership"
        object.__setattr__(self, "scope_source", cleaned_scope)
        object.__setattr__(self, "metadata", MappingProxyType(redact_org_audit_metadata(self.metadata)))

    def to_record(self) -> dict[str, Any]:
        """Serialize immutable redacted event to repository dictionary format."""
        return {
            "event_id": self.event_id,
            "organization_id": self.organization_id,
            "event_type": self.event_type.value,
            "actor_user_id": self.actor_user_id,
            "target_user_id": self.target_user_id,
            "target_resource_id": self.target_resource_id,
            "scope_source": self.scope_source,
            "correlation_id": self.correlation_id,
            "support_reason": self.support_reason,
            "occurred_at": self.occurred_at,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class OrgAuditQuery:
    """Tenant-scoped bounded query for reading organization audit logs."""

    organization_id: str
    page: int = 1
    page_size: int = 20
    event_type: OrgAuditEventType | None = None
    actor_user_id: str | None = None

    def __post_init__(self) -> None:
        org = (self.organization_id or "").strip()
        if not org:
            raise ValidationError("organization_id is required")
        object.__setattr__(self, "organization_id", org)
        req = PageRequest(page=self.page, page_size=self.page_size, max_page_size=100)
        object.__setattr__(self, "page", req.page)
        object.__setattr__(self, "page_size", req.page_size)
        if self.event_type is not None and not isinstance(self.event_type, OrgAuditEventType):
            object.__setattr__(self, "event_type", OrgAuditEventType(str(self.event_type).strip().lower()))
        if self.actor_user_id is not None:
            cleaned_actor = self.actor_user_id.strip()
            object.__setattr__(self, "actor_user_id", cleaned_actor or None)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@runtime_checkable
class OrgAuditRepository(Protocol):
    """Persistence contract for tenant-isolated organization audit trails."""

    def append_event(self, event: OrgAuditEvent) -> OrgAuditEvent: ...

    def list_events_for_org(self, query: OrgAuditQuery) -> PageResult[OrgAuditEvent]: ...

    def count_events_for_org(self, organization_id: str) -> int: ...
