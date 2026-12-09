"""Pure session lifecycle domain entities, rotation invariants, and device metadata."""

import hmac
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional, Tuple

from app.shared.errors import ValidationError


class SessionStatus(str, Enum):
    """Lifecycle status for persistent device sessions."""

    ACTIVE = "active"
    REVOKED = "revoked"
    COMPROMISED = "compromised"
    EXPIRED = "expired"


class SessionRevocationReason(str, Enum):
    """Auditable reason codes for terminating sessions or token families."""

    LOGOUT = "logout"
    LOGOUT_ALL = "logout_all"
    REMOTE_REVOKE = "remote_revoke"
    CREDENTIAL_RESET = "credential_reset"
    CREDENTIAL_CHANGE = "credential_change"
    REUSE_DETECTED = "reuse_detected"
    ACCOUNT_SUSPENDED = "account_suspended"
    ACCOUNT_DISABLED = "account_disabled"


def _utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def mask_ip_prefix(ip_address: Optional[str]) -> str:
    """Minimize stored client IP to a coarse network prefix for privacy-aware diagnostics."""
    raw = (ip_address or "").strip()
    if not raw:
        return "unknown"
    if ":" in raw:
        parts = [p for p in raw.split(":") if p]
        return ":".join(parts[:3]) + "::/48" if len(parts) >= 3 else "ipv6"
    octets = raw.split(".")
    if len(octets) == 4:
        return f"{octets[0]}.{octets[1]}.{octets[2]}.0/24"
    return "unknown"


def summarize_user_agent(user_agent: Optional[str]) -> str:
    """Derive a concise human-readable browser/platform label without raw storage bloat."""
    ua = (user_agent or "").strip()
    if not ua:
        return "Unknown Device"
    lower = ua.lower()
    if "edg/" in lower or "edge" in lower:
        browser = "Edge"
    elif "chrome/" in lower and "chromium" not in lower:
        browser = "Chrome"
    elif "firefox/" in lower:
        browser = "Firefox"
    elif "safari/" in lower and "chrome/" not in lower:
        browser = "Safari"
    elif "playwright" in lower or "headless" in lower:
        browser = "Automated Browser"
    else:
        browser = "Web Client"

    if "windows" in lower:
        os_name = "Windows"
    elif "android" in lower:
        os_name = "Android"
    elif "iphone" in lower or "ipad" in lower or "ios" in lower:
        os_name = "iOS"
    elif "mac os" in lower or "macintosh" in lower:
        os_name = "macOS"
    elif "linux" in lower:
        os_name = "Linux"
    else:
        os_name = "Unknown OS"
    return f"{browser} on {os_name}"


@dataclass(frozen=True)
class DeviceMetadata:
    """Sanitized device context surfaced to session management screens."""

    user_agent: str = ""
    device_label: str = "Unknown Device"
    ip_prefix: str = "unknown"

    @classmethod
    def from_request(cls, *, user_agent: Optional[str], ip_address: Optional[str]) -> "DeviceMetadata":
        ua = (user_agent or "").strip()[:256]
        return cls(
            user_agent=ua,
            device_label=summarize_user_agent(ua),
            ip_prefix=mask_ip_prefix(ip_address),
        )


@dataclass
class SessionEntity:
    """Authenticated user session bound to a single-use refresh token family."""

    session_id: str
    user_id: str
    token_family_id: str
    refresh_token_digest: str
    created_at: datetime
    expires_at: datetime
    last_seen_at: datetime
    device: DeviceMetadata = field(default_factory=DeviceMetadata)
    amr: Tuple[str, ...] = ("pwd",)
    status: SessionStatus = SessionStatus.ACTIVE
    rotation_generation: int = 1
    previous_refresh_digest: Optional[str] = None
    previous_digest_grace_until: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None

    def __post_init__(self) -> None:
        if not self.session_id.strip() or not self.user_id.strip():
            raise ValidationError("Session requires non-empty session_id and user_id")
        if not self.token_family_id.strip() or not self.refresh_token_digest.strip():
            raise ValidationError("Session requires token_family_id and refresh_token_digest")
        if self.rotation_generation < 1:
            raise ValidationError("Session rotation_generation must be at least 1")
        self.created_at = _utc(self.created_at)
        self.expires_at = _utc(self.expires_at)
        self.last_seen_at = _utc(self.last_seen_at)
        if self.previous_digest_grace_until is not None:
            self.previous_digest_grace_until = _utc(self.previous_digest_grace_until)
        if self.revoked_at is not None:
            self.revoked_at = _utc(self.revoked_at)

    def is_expired(self, now: Optional[datetime] = None) -> bool:
        ref = _utc(now or datetime.now(timezone.utc))
        return ref >= self.expires_at

    def is_active(self, now: Optional[datetime] = None) -> bool:
        return self.status == SessionStatus.ACTIVE and not self.is_expired(now)

    def matches_current_digest(self, presented_digest: str) -> bool:
        if not presented_digest:
            return False
        return hmac.compare_digest(self.refresh_token_digest, presented_digest)

    def matches_previous_within_grace(
        self,
        presented_digest: str,
        now: Optional[datetime] = None,
    ) -> bool:
        if not presented_digest or not self.previous_refresh_digest:
            return False
        if self.previous_digest_grace_until is None:
            return False
        ref = _utc(now or datetime.now(timezone.utc))
        if ref > self.previous_digest_grace_until:
            return False
        return hmac.compare_digest(self.previous_refresh_digest, presented_digest)

    def rotate(
        self,
        *,
        new_digest: str,
        new_expires_at: datetime,
        now: Optional[datetime] = None,
        grace_seconds: int = 10,
    ) -> None:
        ref = _utc(now or datetime.now(timezone.utc))
        if not new_digest.strip():
            raise ValidationError("Rotated refresh digest cannot be empty")
        if not self.is_active(ref):
            raise ValidationError("Cannot rotate an inactive or expired session")

        self.previous_refresh_digest = self.refresh_token_digest
        self.previous_digest_grace_until = (
            ref + timedelta(seconds=grace_seconds) if grace_seconds > 0 else ref
        )
        self.refresh_token_digest = new_digest
        self.rotation_generation += 1
        self.last_seen_at = ref
        self.expires_at = _utc(new_expires_at)

    def mark_revoked(
        self,
        *,
        reason: SessionRevocationReason,
        now: Optional[datetime] = None,
    ) -> None:
        ref = _utc(now or datetime.now(timezone.utc))
        self.status = (
            SessionStatus.COMPROMISED
            if reason == SessionRevocationReason.REUSE_DETECTED
            else SessionStatus.REVOKED
        )
        self.revoked_at = ref
        self.revocation_reason = reason.value
        self.previous_digest_grace_until = None
