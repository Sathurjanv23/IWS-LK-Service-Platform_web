"""Pure domain entities, redaction policies, and service for authentication audit trails."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Protocol
from uuid import uuid4

from app.modules.identity.session_domain import mask_ip_prefix, summarize_user_agent
from app.shared.errors import ValidationError

_MASKED_PLACEHOLDER = "[masked]"
_SENSITIVE_FRAGMENTS = (
    "pass",
    "pwd",
    "otp",
    "secret",
    "token",
    "cookie",
    "bearer",
    "credential",
    "private",
    "raw",
    "hash",
    "digest",
    "challenge",
    "signature",
    "recovery",
)
_DEFAULT_RETENTION_DAYS = 90


class AuthAuditEventType(str, Enum):
    """Canonical authentication and account-security audit event types."""

    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILED = "login_failed"
    LOGIN_LOCKED = "login_locked"
    SUSPICIOUS_LOGIN = "suspicious_login"
    ADMIN_LOGIN_SUCCESS = "admin_login_success"
    ADMIN_LOGIN_FAILED = "admin_login_failed"
    SESSION_REFRESHED = "session_refreshed"
    REFRESH_REUSE_DETECTED = "refresh_reuse_detected"
    SESSION_REVOKED = "session_revoked"
    LOGOUT = "logout"
    LOGOUT_ALL = "logout_all"
    CREDENTIAL_CHANGED = "credential_changed"
    CREDENTIAL_RECOVERY_REQUESTED = "credential_recovery_requested"
    CREDENTIAL_RESET = "credential_reset"
    OTP_VERIFIED = "otp_verified"
    OTP_LOCKED = "otp_locked"
    OAUTH_LINKED = "oauth_linked"
    OAUTH_UNLINKED = "oauth_unlinked"
    EMAIL_CHANGE_REQUESTED = "email_change_requested"
    EMAIL_CHANGED = "email_changed"
    MFA_ENABLED = "mfa_enabled"
    MFA_DISABLED = "mfa_disabled"
    MFA_CHALLENGE_FAILED = "mfa_challenge_failed"
    PASSKEY_REGISTERED = "passkey_registered"
    PASSKEY_RENAMED = "passkey_renamed"
    PASSKEY_REMOVED = "passkey_removed"


class AuthAuditOutcome(str, Enum):
    """Outcome classification for audit filtering and alerting."""

    SUCCESS = "success"
    FAILURE = "failure"
    BLOCKED = "blocked"
    ALERT = "alert"


def _utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def mask_email_for_audit(email: Optional[str]) -> Optional[str]:
    """Return a masked email suitable for security logs (e.g. ``a***@iws.lk``)."""
    cleaned = (email or "").strip().lower()
    if not cleaned:
        return None
    local, sep, domain = cleaned.partition("@")
    if not sep or not domain:
        return "***"
    head = local[:1] if local else "*"
    return f"{head}***@{domain}"


def sanitize_audit_metadata(raw: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Strip secrets/sensitive keys and bound string lengths in audit metadata."""
    if not raw:
        return {}
    cleaned: Dict[str, Any] = {}
    for raw_key, value in raw.items():
        key = str(raw_key).strip()[:64]
        if not key:
            continue
        lower_key = key.lower()
        if any(frag in lower_key for frag in _SENSITIVE_FRAGMENTS):
            cleaned[key] = _MASKED_PLACEHOLDER
            continue
        if isinstance(value, (bool, int, float)) or value is None:
            cleaned[key] = value
        elif isinstance(value, (list, tuple)):
            cleaned[key] = [str(item)[:80] for item in list(value)[:10]]
        else:
            cleaned[key] = str(value)[:160]
    return cleaned


@dataclass(frozen=True)
class AuthAuditEvent:
    """Immutable privacy-safe audit record stored in ``auth_audit_logs``."""

    event_id: str
    user_id: Optional[str]
    event_type: AuthAuditEventType
    outcome: AuthAuditOutcome
    actor_role: str = ""
    session_id: Optional[str] = None
    device_label: str = "Unknown Device"
    ip_prefix: str = "unknown"
    target_email_masked: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc) + timedelta(days=_DEFAULT_RETENTION_DAYS)
    )

    def __post_init__(self) -> None:
        if not self.event_id.strip():
            raise ValidationError("Audit event_id is required")


class AuthAuditRepository(Protocol):
    """Persistence contract for structured authentication audit logs."""

    def record_event(self, event: AuthAuditEvent) -> AuthAuditEvent: ...

    def list_for_user(self, user_id: str, *, limit: int = 50) -> List[AuthAuditEvent]: ...


class AuthAuditService:
    """Application service creating validated, redacted authentication audit entries."""

    def __init__(
        self,
        repository: AuthAuditRepository,
        *,
        retention_days: int = _DEFAULT_RETENTION_DAYS,
    ) -> None:
        if retention_days < 1:
            raise ValidationError("Audit log retention_days must be positive")
        self._repo = repository
        self._retention_days = retention_days

    def log_event(
        self,
        *,
        event_type: AuthAuditEventType,
        outcome: AuthAuditOutcome,
        user_id: Optional[str] = None,
        actor_role: str = "",
        session_id: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_label: Optional[str] = None,
        ip_address: Optional[str] = None,
        ip_prefix: Optional[str] = None,
        email: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> AuthAuditEvent:
        ts = _utc(now or datetime.now(timezone.utc))
        resolved_label = (
            (device_label or "").strip()
            or summarize_user_agent(user_agent)
            or "Unknown Device"
        )[:96]
        resolved_prefix = (
            (ip_prefix or "").strip()
            or mask_ip_prefix(ip_address)
            or "unknown"
        )[:64]

        entity = AuthAuditEvent(
            event_id=uuid4().hex,
            user_id=str(user_id).strip() if user_id else None,
            event_type=event_type,
            outcome=outcome,
            actor_role=(actor_role or "").strip().upper()[:32],
            session_id=str(session_id).strip() if session_id else None,
            device_label=resolved_label,
            ip_prefix=resolved_prefix,
            target_email_masked=mask_email_for_audit(email),
            metadata=sanitize_audit_metadata(metadata),
            created_at=ts,
            expires_at=ts + timedelta(days=self._retention_days),
        )
        return self._repo.record_event(entity)

    def list_user_activity(self, user_id: str, *, limit: int = 50) -> List[AuthAuditEvent]:
        cleaned = (user_id or "").strip()
        if not cleaned:
            raise ValidationError("User identifier is required")
        bounded_limit = max(1, min(100, int(limit)))
        return self._repo.list_for_user(cleaned, limit=bounded_limit)
