"""Repository contracts and persisted grant entity models for authorization (Task 009)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Protocol, runtime_checkable

from app.modules.authorization.catalog import CATALOG_VERSION, RoleId
from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import (
    ExplicitGrantRule,
    GrantEffect,
    normalize_utc_timestamp,
)
from app.modules.authorization.scope import GrantScope, ScopeType
from app.shared.errors import ValidationError


def _require_non_blank(value: Optional[str], field_name: str) -> str:
    cleaned = str(value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_name} must be a non-empty string")
    return cleaned


def _optional_clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


@dataclass(frozen=True)
class RoleGrantEntity:
    """Persisted explicit ALLOW/DENY role or permission grant with bounded lifecycle."""

    grant_id: str
    user_id: str
    effect: GrantEffect = GrantEffect.ALLOW
    role_id: Optional[RoleId] = None
    permissions: frozenset[Permission] = frozenset()
    scope: GrantScope = field(default_factory=lambda: GrantScope(ScopeType.PLATFORM, "*"))
    granted_by: Optional[str] = None
    reason: Optional[str] = None
    source: str = "admin_grant"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    effective_from: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revoked_by: Optional[str] = None
    revocation_reason: Optional[str] = None
    catalog_version: str = CATALOG_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "grant_id", _require_non_blank(self.grant_id, "grant_id"))
        object.__setattr__(self, "user_id", _require_non_blank(self.user_id, "user_id"))
        object.__setattr__(self, "granted_by", _optional_clean(self.granted_by))
        object.__setattr__(self, "reason", _optional_clean(self.reason))
        object.__setattr__(self, "revoked_by", _optional_clean(self.revoked_by))
        object.__setattr__(self, "revocation_reason", _optional_clean(self.revocation_reason))
        object.__setattr__(self, "source", _require_non_blank(self.source, "source"))

        if self.role_id is None and not self.permissions:
            raise ValidationError("RoleGrantEntity requires either role_id or permissions")

        object.__setattr__(self, "created_at", normalize_utc_timestamp(self.created_at))
        if self.effective_from is not None:
            object.__setattr__(
                self, "effective_from", normalize_utc_timestamp(self.effective_from)
            )
        if self.expires_at is not None:
            object.__setattr__(self, "expires_at", normalize_utc_timestamp(self.expires_at))
        if self.revoked_at is not None:
            object.__setattr__(self, "revoked_at", normalize_utc_timestamp(self.revoked_at))

        if self.effective_from is not None and self.expires_at is not None:
            if self.expires_at <= self.effective_from:
                raise ValidationError("expires_at must be strictly later than effective_from")

    @property
    def scope_type(self) -> ScopeType:
        """Return the scope category for storage and indexing compatibility."""
        return self.scope.scope_type

    @property
    def scope_id(self) -> str:
        """Return the target scope identifier for storage and indexing compatibility."""
        return self.scope.scope_id

    def to_rule(self) -> ExplicitGrantRule:
        """Convert persisted grant metadata into an engine-evaluable ``ExplicitGrantRule``."""
        return ExplicitGrantRule(
            grant_id=self.grant_id,
            effect=self.effect,
            role_id=self.role_id,
            permissions=self.permissions,
            scope=self.scope,
            effective_from=self.effective_from,
            expires_at=self.expires_at,
            revoked_at=self.revoked_at,
        )

    def is_active_at(self, now: Optional[datetime] = None) -> bool:
        """Return ``True`` only if unrevoked and inside its optional validity window."""
        current = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        return self.to_rule().is_active_at(current)


@dataclass(frozen=True)
class AuthzAuditQuery:
    """Bounded query filter for authorization audit trail retrieval."""

    actor_user_id: Optional[str] = None
    target_user_id: Optional[str] = None
    decision_outcome: Optional[str] = None
    permission: Optional[Permission] = None
    correlation_id: Optional[str] = None
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    limit: int = 50
    offset: int = 0

    def __post_init__(self) -> None:
        if self.limit < 1 or self.limit > 200:
            raise ValidationError("limit must be between 1 and 200")
        if self.offset < 0:
            raise ValidationError("offset must be non-negative")
        object.__setattr__(self, "actor_user_id", _optional_clean(self.actor_user_id))
        object.__setattr__(self, "target_user_id", _optional_clean(self.target_user_id))
        object.__setattr__(self, "decision_outcome", _optional_clean(self.decision_outcome))
        object.__setattr__(self, "correlation_id", _optional_clean(self.correlation_id))
        if self.since is not None:
            object.__setattr__(self, "since", normalize_utc_timestamp(self.since))
        if self.until is not None:
            object.__setattr__(self, "until", normalize_utc_timestamp(self.until))
        if self.since is not None and self.until is not None and self.until < self.since:
            raise ValidationError("until timestamp cannot precede since timestamp")


@runtime_checkable
class RoleGrantRepository(Protocol):
    """Persistence contract for explicit RBAC/ABAC grants and revocations."""

    def create_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity: ...

    def upsert_seed_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity: ...

    def get_grant_by_id(self, grant_id: str) -> Optional[RoleGrantEntity]: ...

    def list_grants_for_user(
        self,
        user_id: str,
        *,
        include_inactive: bool = False,
        now: Optional[datetime] = None,
    ) -> tuple[RoleGrantEntity, ...]: ...

    def revoke_grant(
        self,
        grant_id: str,
        *,
        revoked_by: str,
        revoked_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[RoleGrantEntity]: ...

    def count_active_users_with_role(
        self,
        role_id: RoleId,
        *,
        now: Optional[datetime] = None,
    ) -> int: ...


@runtime_checkable
class AuthorizationAuditRepository(Protocol):
    """Persistence contract for redacted authorization audit events."""

    def append_event(self, event: Mapping[str, Any]) -> str: ...

    def query_events(self, query: AuthzAuditQuery) -> tuple[dict[str, Any], ...]: ...

    def count_events(self, query: AuthzAuditQuery) -> int: ...


@runtime_checkable
class PolicyVersionRepository(Protocol):
    """Persistence contract for monotonic policy version cache invalidation."""

    def get_policy_version(self) -> int: ...

    def bump_policy_version(
        self,
        *,
        updated_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> int: ...
