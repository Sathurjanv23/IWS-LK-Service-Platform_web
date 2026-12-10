"""Pure domain models, sign-count invariants, and repository protocol for WebAuthn passkeys."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional, Protocol, Tuple

from app.shared.errors import AuthenticationError, ValidationError


def _utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def validate_sign_count_progression(previous_count: int, new_count: int) -> None:
    """Enforce W3C WebAuthn counter monotonicity while permitting synced ``sign_count == 0``."""
    prev = int(previous_count)
    nxt = int(new_count)
    if prev < 0 or nxt < 0:
        raise ValidationError("Signature counter cannot be negative")
    if prev == 0 and nxt == 0:
        return
    if nxt <= prev:
        raise AuthenticationError("Authenticator signature counter anomaly detected")


@dataclass(frozen=True)
class PasskeyCredentialEntity:
    """Persistent WebAuthn public-key credential metadata owned by one user."""

    credential_id: str
    user_id: str
    public_key_b64: str
    sign_count: int = 0
    transports: Tuple[str, ...] = ()
    device_name: str = "Passkey"
    backup_eligible: bool = False
    backup_state: bool = False
    aaguid: str = ""
    created_at: datetime = datetime(1970, 1, 1, tzinfo=timezone.utc)
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        if not self.credential_id.strip():
            raise ValidationError("Passkey credential_id is required")
        if not self.user_id.strip():
            raise ValidationError("Passkey user_id is required")
        if not self.public_key_b64.strip():
            raise ValidationError("Passkey public_key_b64 is required")
        if self.sign_count < 0:
            raise ValidationError("Passkey sign_count cannot be negative")

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def normalized_created_at(self) -> datetime:
        return _utc(self.created_at)


class PasskeyCredentialRepository(Protocol):
    """Port for persisting and validating WebAuthn public-key credentials."""

    def create_credential(self, credential: PasskeyCredentialEntity) -> PasskeyCredentialEntity: ...

    def get_active_by_credential_id(self, credential_id: str) -> Optional[PasskeyCredentialEntity]: ...

    def list_active_for_user(self, user_id: str) -> List[PasskeyCredentialEntity]: ...

    def record_assertion_use(
        self,
        credential_id: str,
        *,
        previous_sign_count: int,
        new_sign_count: int,
        now: datetime,
    ) -> bool: ...

    def rename_for_user(
        self,
        credential_id: str,
        *,
        user_id: str,
        device_name: str,
        now: datetime,
    ) -> Optional[PasskeyCredentialEntity]: ...

    def revoke_for_user(self, credential_id: str, *, user_id: str, now: datetime) -> bool: ...
