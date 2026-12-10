"""Application-layer refresh token generation, HMAC digesting, and rotation service."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from uuid import uuid4

from app.modules.identity.domain import AccountStatus
from app.modules.identity.repositories import IdentitySecurityRepository
from app.modules.identity.session_domain import (
    DeviceMetadata,
    SessionEntity,
    SessionRevocationReason,
)
from app.modules.identity.session_repositories import (
    RotationOutcome,
    SessionRepository,
)
from app.shared.errors import AuthenticationError, ValidationError


def generate_opaque_refresh_secret(num_bytes: int = 48) -> str:
    """Generate a high-entropy CSPRNG opaque refresh credential (384 bits default)."""
    if num_bytes < 32:
        raise ValidationError("Refresh credential entropy must be at least 32 bytes")
    return secrets.token_urlsafe(num_bytes)


def digest_refresh_secret(raw_secret: str, *, hmac_key: str) -> str:
    """Compute a non-reversible HMAC-SHA256 digest for safe database storage."""
    if not raw_secret or not hmac_key:
        raise ValidationError("Both refresh value and HMAC key are required")
    return hmac.new(
        hmac_key.encode("utf-8"),
        raw_secret.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@dataclass(frozen=True)
class SessionPolicyConfig:
    """Configuration controlling refresh session lifetime, grace window, and HMAC key."""

    hmac_key: str
    refresh_ttl_days: int = 14
    grace_seconds: int = 10

    def __post_init__(self) -> None:
        if len(self.hmac_key.strip()) < 16:
            raise ValidationError("Session HMAC key must be at least 16 characters")
        if self.refresh_ttl_days < 1:
            raise ValidationError("refresh_ttl_days must be positive")
        if self.grace_seconds < 0:
            raise ValidationError("grace_seconds cannot be negative")


@dataclass(frozen=True)
class IssuedSessionBundle:
    """Created session paired with its one-time plaintext refresh value."""

    session: SessionEntity
    raw_refresh_value: str


@dataclass(frozen=True)
class RotatedSessionBundle:
    """Outcome of a refresh operation; new_refresh_value is None on bounded grace replay."""

    session: SessionEntity
    new_refresh_value: Optional[str]
    grace_replay: bool = False


@dataclass(frozen=True)
class ActiveSessionView:
    """Privacy-safe session representation for device management UIs."""

    session_id: str
    device_label: str
    ip_prefix: str
    amr: List[str]
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool = False


class SessionLifecycleService:
    """Issues, validates, rotates, and detects reuse across device sessions."""

    def __init__(
        self,
        sessions: SessionRepository,
        config: SessionPolicyConfig,
    ) -> None:
        self._sessions = sessions
        self._config = config

    def issue_session(
        self,
        *,
        user_id: str,
        device: DeviceMetadata,
        amr: Tuple[str, ...] = ("pwd",),
        now: Optional[datetime] = None,
    ) -> IssuedSessionBundle:
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        raw_refresh = generate_opaque_refresh_secret()
        digest = digest_refresh_secret(raw_refresh, hmac_key=self._config.hmac_key)
        entity = SessionEntity(
            session_id=uuid4().hex,
            user_id=user_id,
            token_family_id=uuid4().hex,
            refresh_token_digest=digest,
            created_at=ref,
            expires_at=ref + timedelta(days=self._config.refresh_ttl_days),
            last_seen_at=ref,
            device=device,
            amr=amr,
        )
        persisted = self._sessions.create_session(entity)
        return IssuedSessionBundle(session=persisted, raw_refresh_value=raw_refresh)

    def rotate_session(
        self,
        presented_raw_refresh: str,
        *,
        now: Optional[datetime] = None,
    ) -> RotatedSessionBundle:
        raw_value = (presented_raw_refresh or "").strip()
        if len(raw_value) < 32:
            raise AuthenticationError("Invalid or expired refresh session")

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        presented_digest = digest_refresh_secret(raw_value, hmac_key=self._config.hmac_key)
        next_raw = generate_opaque_refresh_secret()
        next_digest = digest_refresh_secret(next_raw, hmac_key=self._config.hmac_key)
        new_exp = ref + timedelta(days=self._config.refresh_ttl_days)

        result = self._sessions.rotate_refresh_token(
            presented_digest=presented_digest,
            new_digest=next_digest,
            new_expires_at=new_exp,
            now=ref,
            grace_seconds=self._config.grace_seconds,
        )

        if result.outcome == RotationOutcome.ROTATED and result.session is not None:
            return RotatedSessionBundle(
                session=result.session,
                new_refresh_value=next_raw,
                grace_replay=False,
            )

        if result.outcome == RotationOutcome.GRACE_REPLAY and result.session is not None:
            return RotatedSessionBundle(
                session=result.session,
                new_refresh_value=None,
                grace_replay=True,
            )

        if result.outcome == RotationOutcome.REUSE_DETECTED:
            raise AuthenticationError("Refresh token reuse detected; session family revoked")

        raise AuthenticationError("Invalid or expired refresh session")


class SessionRevocationService:
    """Coordinated single-session, bulk-device, credential-change, and account-lock revocation."""

    def __init__(
        self,
        sessions: SessionRepository,
        identity_security: IdentitySecurityRepository,
    ) -> None:
        self._sessions = sessions
        self._identity_security = identity_security

    def revoke_single_session(
        self,
        *,
        session_id: str,
        user_id: Optional[str] = None,
        reason: SessionRevocationReason = SessionRevocationReason.LOGOUT,
        now: Optional[datetime] = None,
    ) -> bool:
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        return self._sessions.revoke_session(
            session_id,
            user_id=user_id,
            now=ref,
            reason=reason,
        )

    def revoke_other_sessions(
        self,
        *,
        user_id: str,
        current_session_id: str,
        now: Optional[datetime] = None,
    ) -> int:
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        return self._sessions.revoke_all_for_user(
            user_id,
            now=ref,
            reason=SessionRevocationReason.LOGOUT_ALL,
            except_session_id=current_session_id,
        )

    def revoke_all_sessions(
        self,
        *,
        user_id: str,
        reason: SessionRevocationReason,
        except_session_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> int:
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        count = self._sessions.revoke_all_for_user(
            user_id,
            now=ref,
            reason=reason,
            except_session_id=except_session_id,
        )
        if except_session_id is None:
            self._identity_security.set_tokens_valid_after(user_id, valid_after=ref)
        return count

    def revoke_on_credential_change(
        self,
        *,
        user_id: str,
        reason: SessionRevocationReason = SessionRevocationReason.CREDENTIAL_CHANGE,
        keep_session_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> int:
        return self.revoke_all_sessions(
            user_id=user_id,
            reason=reason,
            except_session_id=keep_session_id,
            now=now,
        )

    def revoke_on_account_lock(
        self,
        *,
        user_id: str,
        target_status: AccountStatus,
        now: Optional[datetime] = None,
    ) -> int:
        reason = (
            SessionRevocationReason.ACCOUNT_DISABLED
            if target_status == AccountStatus.DISABLED
            else SessionRevocationReason.ACCOUNT_SUSPENDED
        )
        return self.revoke_all_sessions(
            user_id=user_id,
            reason=reason,
            except_session_id=None,
            now=now,
        )

    def list_active_sessions(
        self,
        *,
        user_id: str,
        current_session_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> List[ActiveSessionView]:
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        sessions = self._sessions.list_active_for_user(user_id, now=ref)
        return [
            ActiveSessionView(
                session_id=sess.session_id,
                device_label=sess.device.device_label,
                ip_prefix=sess.device.ip_prefix,
                amr=list(sess.amr),
                created_at=sess.created_at,
                last_seen_at=sess.last_seen_at,
                expires_at=sess.expires_at,
                is_current=bool(current_session_id and sess.session_id == current_session_id),
            )
            for sess in sessions
        ]
