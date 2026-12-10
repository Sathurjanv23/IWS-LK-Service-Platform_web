"""Application service managing purpose-bound hashed OTPs and one-time auth links."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from app.modules.identity.token_domain import (
    AuthTokenEntity,
    AuthTokenPurpose,
    AuthTokenRepository,
    digest_purpose_secret,
    generate_csprng_otp,
    generate_csprng_secret,
)
from app.shared.errors import AuthenticationError, ValidationError


@dataclass(frozen=True)
class IssuedEphemeralCredential:
    """Returned to callers at delivery time; plaintext value is never persisted."""

    entity: AuthTokenEntity
    plaintext_value: str


class AuthTokenService:
    """Issues and atomically consumes single-use hashed OTP codes and auth tokens."""

    def __init__(self, repo: AuthTokenRepository, *, pepper: str) -> None:
        if len((pepper or "").strip()) < 16:
            raise ValidationError("AuthTokenService pepper must be at least 16 characters")
        self._repo = repo
        self._pepper = pepper

    def issue_otp(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        ttl_minutes: int,
        max_attempts: int = 5,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> IssuedEphemeralCredential:
        cleaned_dest = (destination or "").strip().lower()
        if not cleaned_dest:
            raise ValidationError("Destination email is required for OTP issuance")
        if ttl_minutes < 1 or max_attempts < 1:
            raise ValidationError("OTP lifetime and max attempts must be positive")

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        code = generate_csprng_otp()
        digest = digest_purpose_secret(
            purpose=purpose,
            destination=cleaned_dest,
            raw_value=code,
            pepper=self._pepper,
        )
        entity = AuthTokenEntity(
            token_id=uuid4().hex,
            token_hash=digest,
            purpose=purpose,
            destination=cleaned_dest,
            user_id=user_id,
            created_at=ref,
            expires_at=ref + timedelta(minutes=ttl_minutes),
            attempts=0,
            max_attempts=max_attempts,
            exhausted=False,
            metadata=dict(metadata or {}),
        )
        saved = self._repo.issue_token(entity, replace_active=True)
        return IssuedEphemeralCredential(entity=saved, plaintext_value=code)

    def verify_and_consume_otp(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        candidate_code: str,
        user_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> AuthTokenEntity:
        cleaned_dest = (destination or "").strip().lower()
        cleaned_code = (candidate_code or "").strip()
        if not cleaned_dest or not cleaned_code.isdigit() or len(cleaned_code) != 6:
            raise ValidationError("OTP must be a valid 6-digit code")

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        digest = digest_purpose_secret(
            purpose=purpose,
            destination=cleaned_dest,
            raw_value=cleaned_code,
            pepper=self._pepper,
        )
        consumed = self._repo.consume_by_hash(
            token_hash=digest,
            purpose=purpose,
            now=ref,
            destination=cleaned_dest,
            user_id=user_id,
        )
        if consumed is not None:
            return consumed

        active = self._repo.get_active(
            purpose=purpose,
            destination=cleaned_dest,
            user_id=user_id,
        )
        if active is None:
            raise AuthenticationError("No active verification code found or code expired")
        if not active.is_usable(ref):
            raise AuthenticationError("Verification code has expired or exceeded attempts")

        updated = self._repo.record_failed_attempt(
            purpose=purpose,
            destination=cleaned_dest,
            user_id=user_id,
            now=ref,
            max_attempts=active.max_attempts,
        )
        if updated and updated.exhausted:
            raise AuthenticationError("Too many invalid verification attempts; code invalidated")
        raise AuthenticationError("Invalid verification code")

    def issue_secret_token(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        ttl_minutes: int,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> IssuedEphemeralCredential:
        cleaned_dest = (destination or "").strip().lower()
        if not cleaned_dest or ttl_minutes < 1:
            raise ValidationError("Destination and positive TTL are required")

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        raw_secret = generate_csprng_secret(32)
        digest = digest_purpose_secret(
            purpose=purpose,
            raw_value=raw_secret,
            pepper=self._pepper,
            destination="",
        )
        entity = AuthTokenEntity(
            token_id=uuid4().hex,
            token_hash=digest,
            purpose=purpose,
            destination=cleaned_dest,
            user_id=user_id,
            created_at=ref,
            expires_at=ref + timedelta(minutes=ttl_minutes),
            attempts=0,
            max_attempts=1,
            exhausted=False,
            metadata=dict(metadata or {}),
        )
        saved = self._repo.issue_token(entity, replace_active=True)
        return IssuedEphemeralCredential(entity=saved, plaintext_value=raw_secret)

    def consume_secret_token(
        self,
        *,
        purpose: AuthTokenPurpose,
        raw_value: str,
        now: Optional[datetime] = None,
    ) -> AuthTokenEntity:
        cleaned = (raw_value or "").strip()
        if len(cleaned) < 24:
            raise AuthenticationError("Invalid or expired token")

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        digest = digest_purpose_secret(
            purpose=purpose,
            raw_value=cleaned,
            pepper=self._pepper,
            destination="",
        )
        consumed = self._repo.consume_by_hash(
            token_hash=digest,
            purpose=purpose,
            now=ref,
        )
        if consumed is None:
            raise AuthenticationError("Invalid or expired token")
        return consumed

    def simulate_secret_token_work(self, *, purpose: AuthTokenPurpose) -> None:
        """Execute equivalent CSPRNG + HMAC digest work on ineligible recovery lookups."""
        digest_purpose_secret(
            purpose=purpose,
            raw_value=generate_csprng_secret(32),
            pepper=self._pepper,
            destination="",
        )
