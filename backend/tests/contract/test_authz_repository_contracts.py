"""Contract tests for authorization repository protocols and entities (Task 009)."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Optional

import pytest
from app.modules.authorization import (
    AuthorizationAuditRepository,
    AuthzAuditQuery,
    GrantEffect,
    GrantScope,
    Permission,
    PolicyVersionRepository,
    RoleGrantEntity,
    RoleGrantRepository,
    RoleId,
    ScopeType,
)
from app.modules.authorization.engine import normalize_utc_timestamp
from app.shared.errors import DuplicateResourceError, ValidationError


class InMemoryRoleGrantRepository:
    """Reference in-memory double proving ``RoleGrantRepository`` protocol semantics."""

    def __init__(self) -> None:
        self._grants: dict[str, RoleGrantEntity] = {}

    def _compound_key(self, grant: RoleGrantEntity) -> tuple[Any, ...]:
        return (
            grant.user_id,
            grant.effect.value,
            grant.role_id.value if grant.role_id else None,
            tuple(sorted(p.value for p in grant.permissions)),
            grant.scope_type.value,
            grant.scope_id,
        )

    def create_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity:
        if grant.grant_id in self._grants:
            raise DuplicateResourceError(f"Grant '{grant.grant_id}' already exists")
        target_key = self._compound_key(grant)
        for existing in self._grants.values():
            if existing.revoked_at is None and self._compound_key(existing) == target_key:
                raise DuplicateResourceError("Active grant with matching tuple already exists")
        self._grants[grant.grant_id] = grant
        return grant

    def upsert_seed_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity:
        target_key = self._compound_key(grant)
        for existing in self._grants.values():
            if existing.revoked_at is None and self._compound_key(existing) == target_key:
                return existing
        return self.create_grant(grant)

    def get_grant_by_id(self, grant_id: str) -> Optional[RoleGrantEntity]:
        return self._grants.get(grant_id)

    def list_grants_for_user(
        self,
        user_id: str,
        *,
        include_inactive: bool = False,
        now: Optional[datetime] = None,
    ) -> tuple[RoleGrantEntity, ...]:
        ref = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        matched = [g for g in self._grants.values() if g.user_id == user_id]
        if not include_inactive:
            matched = [g for g in matched if g.is_active_at(ref)]
        return tuple(sorted(matched, key=lambda item: item.created_at))

    def revoke_grant(
        self,
        grant_id: str,
        *,
        revoked_by: str,
        revoked_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[RoleGrantEntity]:
        existing = self._grants.get(grant_id)
        if existing is None or existing.revoked_at is not None:
            return None
        updated = replace(
            existing,
            revoked_by=revoked_by,
            revoked_at=normalize_utc_timestamp(revoked_at),
            revocation_reason=reason,
        )
        self._grants[grant_id] = updated
        return updated

    def count_active_users_with_role(
        self,
        role_id: RoleId,
        *,
        now: Optional[datetime] = None,
    ) -> int:
        ref = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        users = {
            g.user_id
            for g in self._grants.values()
            if g.effect == GrantEffect.ALLOW and g.role_id == role_id and g.is_active_at(ref)
        }
        return len(users)


class InMemoryAuthorizationAuditRepository:
    """Reference in-memory double proving ``AuthorizationAuditRepository`` semantics."""

    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []

    def append_event(self, event: Mapping[str, Any]) -> str:
        stored = deepcopy(dict(event))
        event_id = str(stored.get("event_id") or f"evt-{len(self._events) + 1}")
        stored["event_id"] = event_id
        self._events.append(stored)
        return event_id

    def _matches(self, doc: Mapping[str, Any], query: AuthzAuditQuery) -> bool:
        if query.actor_user_id and doc.get("actor_user_id") != query.actor_user_id:
            return False
        if query.target_user_id and doc.get("target_user_id") != query.target_user_id:
            return False
        if query.decision_outcome and doc.get("decision_outcome") != query.decision_outcome:
            return False
        if query.permission and doc.get("permission") != query.permission.value:
            return False
        if query.correlation_id and doc.get("correlation_id") != query.correlation_id:
            return False
        return True

    def query_events(self, query: AuthzAuditQuery) -> tuple[dict[str, Any], ...]:
        filtered = [deepcopy(doc) for doc in self._events if self._matches(doc, query)]
        sliced = filtered[query.offset : query.offset + query.limit]
        return tuple(sliced)

    def count_events(self, query: AuthzAuditQuery) -> int:
        return sum(1 for doc in self._events if self._matches(doc, query))


class InMemoryPolicyVersionRepository:
    """Reference in-memory double proving ``PolicyVersionRepository`` semantics."""

    def __init__(self, initial: int = 1) -> None:
        self._version = initial

    def get_policy_version(self) -> int:
        return self._version

    def bump_policy_version(
        self,
        *,
        updated_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> int:
        self._version += 1
        return self._version


def test_authorization_repository_protocols_are_runtime_checkable() -> None:
    assert isinstance(InMemoryRoleGrantRepository(), RoleGrantRepository)
    assert isinstance(InMemoryAuthorizationAuditRepository(), AuthorizationAuditRepository)
    assert isinstance(InMemoryPolicyVersionRepository(), PolicyVersionRepository)


def test_role_grant_entity_and_repository_contract_lifecycle() -> None:
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    repo = InMemoryRoleGrantRepository()

    grant = RoleGrantEntity(
        grant_id="g-1",
        user_id="user-1",
        effect=GrantEffect.ALLOW,
        role_id=RoleId.SUPPORT_ADMIN,
        scope=GrantScope(ScopeType.PLATFORM, "*"),
        granted_by="super-1",
        created_at=now,
        expires_at=now + timedelta(hours=2),
    )
    assert grant.scope_type == ScopeType.PLATFORM
    assert grant.scope_id == "*"
    assert repo.create_grant(grant).grant_id == "g-1"

    assert repo.upsert_seed_grant(
        replace(grant, grant_id="g-duplicate-seed")
    ).grant_id == "g-1"

    with pytest.raises(DuplicateResourceError):
        repo.create_grant(replace(grant, grant_id="g-dup"))

    assert repo.count_active_users_with_role(RoleId.SUPPORT_ADMIN, now=now) == 1
    assert repo.revoke_grant("g-1", revoked_by="super-1", revoked_at=now + timedelta(minutes=5)) is not None
    assert repo.revoke_grant("g-1", revoked_by="super-1", revoked_at=now + timedelta(minutes=6)) is None
    assert len(repo.list_grants_for_user("user-1", include_inactive=False, now=now)) == 0
    assert len(repo.list_grants_for_user("user-1", include_inactive=True, now=now)) == 1
    assert repo.count_active_users_with_role(RoleId.SUPPORT_ADMIN, now=now) == 0


def test_authorization_audit_and_policy_version_contracts() -> None:
    audit_repo = InMemoryAuthorizationAuditRepository()
    eid = audit_repo.append_event(
        {
            "actor_user_id": "u-1",
            "decision_outcome": "allow",
            "permission": Permission.TASK_READ.value,
            "correlation_id": "corr-1",
        }
    )
    assert eid == "evt-1"
    events = audit_repo.query_events(AuthzAuditQuery(permission=Permission.TASK_READ))
    assert len(events) == 1
    assert audit_repo.count_events(AuthzAuditQuery(correlation_id="corr-1")) == 1

    version_repo = InMemoryPolicyVersionRepository()
    assert version_repo.get_policy_version() == 1
    assert version_repo.bump_policy_version(updated_by="super-1", reason="grant") == 2


def test_role_grant_and_audit_query_validation_fail_closed() -> None:
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    with pytest.raises(ValidationError):
        RoleGrantEntity(grant_id="  ", user_id="u-1", role_id=RoleId.CLIENT)
    with pytest.raises(ValidationError):
        RoleGrantEntity(grant_id="g-1", user_id="u-1")
    with pytest.raises(ValidationError):
        RoleGrantEntity(
            grant_id="g-1",
            user_id="u-1",
            role_id=RoleId.CLIENT,
            effective_from=now,
            expires_at=now,
        )
    with pytest.raises(ValidationError):
        AuthzAuditQuery(limit=0)
    with pytest.raises(ValidationError):
        AuthzAuditQuery(offset=-1)
    with pytest.raises(ValidationError):
        AuthzAuditQuery(since=now, until=now - timedelta(seconds=1))
