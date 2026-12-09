"""Repository contracts for Identity, Credentials, External Identities, and Worker profiles."""

from datetime import datetime
from typing import Any, Dict, Optional, Protocol, runtime_checkable

from app.modules.identity.domain import (
    AccountStatus,
    ExternalIdentity,
    ExternalProvider,
    LoginThrottleState,
)


@runtime_checkable
class UserRepository(Protocol):
    """Core user lookup and profile update contract preserved for existing services."""

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]: ...

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]: ...

    def update_profile(self, user_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]: ...


@runtime_checkable
class IdentityLookupRepository(Protocol):
    """Typed read and creation contracts for enterprise identity resolution."""

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]: ...

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]: ...

    def get_by_normalized_email(self, normalized_email: str) -> Optional[Dict[str, Any]]: ...

    def get_by_external_identity(
        self,
        provider: ExternalProvider,
        provider_subject: str,
    ) -> Optional[Dict[str, Any]]: ...

    def create_user(self, document: Dict[str, Any]) -> Dict[str, Any]: ...


@runtime_checkable
class IdentityCredentialRepository(Protocol):
    """Atomic credential rotation and email verification contracts."""

    def update_password_if_matches(
        self,
        user_id: str,
        expected_password_hash: str,
        new_password_hash: str,
        *,
        password_scheme: str,
        updated_at: datetime,
        rehashed_at: Optional[datetime] = None,
    ) -> bool: ...

    def set_password(
        self,
        user_id: str,
        new_password_hash: str,
        *,
        password_scheme: str,
        updated_at: datetime,
    ) -> bool: ...

    def mark_email_verified(
        self,
        user_id: str,
        *,
        verified_at: datetime,
        method: str,
        target_status: Optional[AccountStatus] = None,
    ) -> Optional[Dict[str, Any]]: ...


@runtime_checkable
class ExternalIdentityRepository(Protocol):
    """Contract for binding and removing verified external identity providers."""

    def link_external_identity(
        self,
        user_id: str,
        identity: ExternalIdentity,
    ) -> Optional[Dict[str, Any]]: ...

    def unlink_external_identity(
        self,
        user_id: str,
        provider: ExternalProvider,
        *,
        updated_at: datetime,
    ) -> Optional[Dict[str, Any]]: ...


@runtime_checkable
class IdentitySecurityRepository(Protocol):
    """Contract for authentication throttling state and administrative lifecycle updates."""

    def record_failed_login(
        self,
        user_id: str,
        *,
        now: datetime,
        max_attempts: int = 5,
        lock_minutes: int = 15,
    ) -> Optional[LoginThrottleState]: ...

    def reset_login_throttle(self, user_id: str, *, now: datetime) -> bool: ...

    def update_status(
        self,
        user_id: str,
        target_status: AccountStatus,
        *,
        updated_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]: ...

    def set_tokens_valid_after(self, user_id: str, *, valid_after: datetime) -> bool: ...


@runtime_checkable
class IdentityRepository(
    UserRepository,
    IdentityLookupRepository,
    IdentityCredentialRepository,
    ExternalIdentityRepository,
    IdentitySecurityRepository,
    Protocol,
):
    """Unified repository contract implemented by MongoUserRepository in Task 007."""
