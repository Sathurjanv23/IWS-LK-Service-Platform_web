"""Integration tests for MongoRoleGrantRepository and MongoPolicyVersionRepository (Task 013)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.repositories import (
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.modules.authorization import (
    GrantEffect,
    GrantScope,
    Permission,
    PolicyVersionRepository,
    RoleGrantEntity,
    RoleGrantRepository,
    RoleId,
    ScopeType,
)
from app.shared.errors import DuplicateResourceError


def test_mongo_grant_repository_implements_protocols_and_crud(isolated_mongo_db) -> None:
    grant_repo = MongoRoleGrantRepository(isolated_mongo_db)
    version_repo = MongoPolicyVersionRepository(isolated_mongo_db)
    assert isinstance(grant_repo, RoleGrantRepository)
    assert isinstance(version_repo, PolicyVersionRepository)

    now = datetime(2026, 12, 25, 14, 0, tzinfo=timezone.utc)
    grant = RoleGrantEntity(
        grant_id="grant-support-1",
        user_id="user-101",
        effect=GrantEffect.ALLOW,
        role_id=RoleId.SUPPORT_ADMIN,
        scope=GrantScope(ScopeType.PLATFORM, "*"),
        granted_by="super-1",
        reason="Support desk rotation",
        created_at=now,
        effective_from=now - timedelta(minutes=5),
        expires_at=now + timedelta(hours=4),
    )

    saved = grant_repo.create_grant(grant)
    assert saved.grant_id == "grant-support-1"
    loaded = grant_repo.get_grant_by_id("grant-support-1")
    assert loaded is not None
    assert loaded.role_id == RoleId.SUPPORT_ADMIN
    assert grant_repo.count_active_users_with_role(RoleId.SUPPORT_ADMIN, now=now) == 1

    # Duplicate active tuple rejected fail-closed
    with pytest.raises(DuplicateResourceError):
        grant_repo.create_grant(
            RoleGrantEntity(
                grant_id="grant-support-dup",
                user_id="user-101",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                scope=GrantScope(ScopeType.PLATFORM, "*"),
                created_at=now,
            )
        )

    # Seed upsert returns existing grant idempotently
    seeded = grant_repo.upsert_seed_grant(
        RoleGrantEntity(
            grant_id="grant-seed-ignored",
            user_id="user-101",
            effect=GrantEffect.ALLOW,
            role_id=RoleId.SUPPORT_ADMIN,
            scope=GrantScope(ScopeType.PLATFORM, "*"),
            created_at=now,
        )
    )
    assert seeded.grant_id == "grant-support-1"

    # Revoke atomically clears active_grant_key so subsequent re-grant succeeds
    revoked = grant_repo.revoke_grant(
        "grant-support-1",
        revoked_by="super-1",
        revoked_at=now + timedelta(minutes=10),
        reason="Rotation ended",
    )
    assert revoked is not None
    assert revoked.revoked_at is not None
    assert grant_repo.revoke_grant("grant-support-1", revoked_by="super-1", revoked_at=now) is None
    assert grant_repo.list_grants_for_user("user-101", include_inactive=False, now=now) == ()
    assert len(grant_repo.list_grants_for_user("user-101", include_inactive=True, now=now)) == 1
    assert grant_repo.count_active_users_with_role(RoleId.SUPPORT_ADMIN, now=now) == 0

    regranted = grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="grant-support-2",
            user_id="user-101",
            effect=GrantEffect.ALLOW,
            role_id=RoleId.SUPPORT_ADMIN,
            scope=GrantScope(ScopeType.PLATFORM, "*"),
            granted_by="super-1",
            created_at=now + timedelta(minutes=15),
        )
    )
    assert regranted.grant_id == "grant-support-2"
    assert grant_repo.count_active_users_with_role(RoleId.SUPPORT_ADMIN, now=now) == 1


def test_mongo_grant_repository_effective_windows_and_explicit_deny(isolated_mongo_db) -> None:
    grant_repo = MongoRoleGrantRepository(isolated_mongo_db)
    t0 = datetime(2026, 12, 25, 14, 0, tzinfo=timezone.utc)

    grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="future-allow",
            user_id="u-2",
            effect=GrantEffect.ALLOW,
            role_id=RoleId.VERIFICATION_ADMIN,
            effective_from=t0 + timedelta(hours=1),
            expires_at=t0 + timedelta(hours=2),
            created_at=t0,
        )
    )
    grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="active-deny",
            user_id="u-2",
            effect=GrantEffect.DENY,
            permissions=frozenset({Permission.TASK_CREATE}),
            scope=GrantScope(ScopeType.RESOURCE, "task-77"),
            created_at=t0,
        )
    )

    active_at_t0 = grant_repo.list_grants_for_user("u-2", include_inactive=False, now=t0)
    assert [g.grant_id for g in active_at_t0] == ["active-deny"]

    deny_list = grant_repo.list_grants(user_id="u-2", effect=GrantEffect.DENY, now=t0)
    assert len(deny_list) == 1
    assert deny_list[0].scope_id == "task-77"

    active_later = grant_repo.list_grants_for_user(
        "u-2",
        include_inactive=False,
        now=t0 + timedelta(hours=1, minutes=30),
    )
    assert [g.grant_id for g in active_later] == ["future-allow", "active-deny"]


def test_mongo_policy_version_repository_increments_monotonically(isolated_mongo_db) -> None:
    version_repo = MongoPolicyVersionRepository(isolated_mongo_db)
    assert version_repo.get_policy_version() == 1
    assert version_repo.bump_policy_version(updated_by="super-1", reason="initial grant") == 2
    assert version_repo.get_policy_version() == 2
    assert version_repo.bump_policy_version(updated_by="super-1", reason="revoke") == 3
    assert version_repo.get_policy_version() == 3
