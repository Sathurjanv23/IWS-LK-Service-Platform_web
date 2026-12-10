"""Pure domain entities, purpose bindings, and HMAC digest helpers for ephemeral auth tokens."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Protocol

from app.shared.errors import ValidationError


class AuthTokenPurpose(str, Enum):
    """Strict purpose isolation preventing cross-flow token/OTP substitution."""

    EMAIL_VERIFY_OTP = "email_verify_otp"
    EMAIL_CHANGE_OTP = "email_change_otp"
    CREDENTIAL_RECOVERY = "credential_recovery"
    MAGIC_LOGIN = "magic_login"
    ADMIN_INVITE = "admin_invite"
    OAUTH_EXCHANGE = "oauth_exchange"
    OAUTH_TX = "oauth_tx"
    WEBAUTHN_REGISTER = "webauthn_register"
    WEBAUTHN_ASSERT = "webauthn_assert"


def _utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def generate_csprng_otp() -> str:
    """Generate a 6-digit numeric one-time code using cryptographic randomness."""
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_csprng_secret(num_bytes: int = 32) -> str:
    """Generate a high-entropy CSPRNG URL-safe credential."""
    if num_bytes < 24:
        raise ValidationError("Token entropy must be at least 24 bytes")
    return secrets.token_urlsafe(num_bytes)


def digest_purpose_secret(
    *,
    purpose: AuthTokenPurpose,
    raw_value: str,
    pepper: str,
    destination: str = "",
) -> str:
    """Compute a non-reversible HMAC-SHA256 digest bound to purpose and optional destination."""
    cleaned_raw = (raw_value or "").strip()
    cleaned_pepper = (pepper or "").strip()
    if not cleaned_raw or len(cleaned_pepper) < 16:
        raise ValidationError("Valid secret input and cryptographic pepper are required")
    cleaned_dest = (destination or "").strip().lower()
    message = f"{purpose.value}:{cleaned_dest}:{cleaned_raw}".encode("utf-8")
    return hmac.new(cleaned_pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()


@dataclass
class AuthTokenEntity:
    """Single-use hashed ephemeral credential persisted in ``auth_tokens``."""

    token_id: str
    token_hash: str
    purpose: AuthTokenPurpose
    destination: str
    created_at: datetime
    expires_at: datetime
    user_id: Optional[str] = None
    attempts: int = 0
    max_attempts: int = 5
    exhausted: bool = False
    used_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_usable(self, now: Optional[datetime] = None) -> bool:
        ref = _utc(now or datetime.now(timezone.utc))
        return (
            self.used_at is None
            and not self.exhausted
            and self.attempts < self.max_attempts
            and ref < _utc(self.expires_at)
        )


class AuthTokenRepository(Protocol):
    """Repository port for purpose-bound hashed auth tokens and OTP codes."""

    def issue_token(
        self,
        entity: AuthTokenEntity,
        *,
        replace_active: bool = True,
    ) -> AuthTokenEntity: ...

    def consume_by_hash(
        self,
        *,
        token_hash: str,
        purpose: AuthTokenPurpose,
        now: datetime,
        destination: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]: ...

    def record_failed_attempt(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        now: datetime,
        max_attempts: int,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]: ...

    def get_active(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]: ...

    def invalidate_active(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> int: ...
