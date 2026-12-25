"""Integration and concurrency tests for PrincipalAuthorizationResolver and seed_initial_grants (Task 015)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.infrastructure.database.repositories import (
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.modules.authorization import (
    AuthorizationPolicyEngine,
    GrantEffect,
    Permission,
    PolicyContext,
    PrincipalAuthorizationResolver,
    RoleGrantEntity,
    RoleId,
    effective_permissions_for_principal,
    effective_roles_for_principal,
    seed_initial_grants,
)


def test_resolver_merges_legacy_roles_and_invalidates_on_policy_version_and_suspension(
    isolated_mongo_db,
) -> None:
    grant_repo = MongoRoleGrantRepository(isolated_mongo_db)
    version_repo = MongoPolicyVersionRepository(isolated_mongo_db)

    users = {
        "biz-1": {"_id": "biz-1", "role": "BUSINESS", "status": "Active"},
        "ver-1": {
            "_id": "ver-1",
            "role": "ADMIN",
            "admin_role": "VERIFICATION_ADMIN",
            "status": "Active",
        },
        "susp-1": {"_id": "susp-1", "role": "ADMIN", "admin_role": "SUPER_ADMIN", "status": "Active"},
    }

    class DictUserRepo:
        def get_by_id(self, user_id: str):
            return users.get(user_id)

    resolver = PrincipalAuthorizationResolver(
        grant_repo=grant_repo,
        version_repo=version_repo,
        user_repo=DictUserRepo(),
    )
    engine = AuthorizationPolicyEngine()

    # BUSINESS user inherits full CLIENT permission parity immediately
    biz = resolver.resolve_principal("biz-1")
    assert effective_roles_for_principal(biz) == (RoleId.BUSINESS,)
    assert Permission.TASK_CREATE in effective_permissions_for_principal(biz)
    assert engine.evaluate(biz, PolicyContext(permission=Permission.CLIENT_DASHBOARD_READ)).allowed is True

    # Cached grant lookup works cleanly until policy_version bumps
    ver1_initial = resolver.resolve_principal("ver-1")
    assert (
        engine.evaluate(ver1_initial, PolicyContext(permission=Permission.DISPUTE_MANAGE)).allowed
        is False
    )

    now = datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc)
    grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="grant-ver-dispute",
            user_id="ver-1",
            effect=GrantEffect.ALLOW,
            permissions=frozenset({Permission.DISPUTE_MANAGE}),
            granted_by="super-1",
            created_at=now,
        )
    )
    version_repo.bump_policy_version(updated_by="super-1", reason="add dispute permission")

    ver1_refreshed = resolver.resolve_principal("ver-1")
    assert ver1_refreshed.policy_version == 2
    assert (
        engine.evaluate(ver1_refreshed, PolicyContext(permission=Permission.DISPUTE_MANAGE)).allowed
        is True
    )
    assert resolver.cache_stats()["version_invalidations"] >= 1

    # Immediate user suspension fails closed even without policy_version bump
    assert (
        engine.evaluate(
            resolver.resolve_principal("susp-1"),
            PolicyContext(permission=Permission.ADMIN_ACCOUNT_LIST),
        ).allowed
        is True
    )
    users["susp-1"]["status"] = "Suspended"
    assert (
        engine.evaluate(
            resolver.resolve_principal("susp-1"),
            PolicyContext(permission=Permission.ADMIN_ACCOUNT_LIST),
        ).allowed
        is False
    )

    # Explicit DENY grant overrides catalog role permissions cleanly
    grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="deny-biz-task-create",
            user_id="biz-1",
            effect=GrantEffect.DENY,
            permissions=frozenset({Permission.TASK_CREATE}),
            granted_by="super-1",
            created_at=now,
        )
    )
    version_repo.bump_policy_version(updated_by="super-1", reason="explicit deny")
    biz_denied = resolver.resolve_principal("biz-1")
    assert Permission.TASK_CREATE not in effective_permissions_for_principal(biz_denied)


def test_seed_initial_grants_is_idempotent_and_skips_inactive_or_unknown(isolated_mongo_db) -> None:
    grant_repo = MongoRoleGrantRepository(isolated_mongo_db)
    version_repo = MongoPolicyVersionRepository(isolated_mongo_db)
    sample_users = [
        {"_id": "u-client", "role": "CLIENT", "status": "Active"},
        {"_id": "u-biz", "role": "BUSINESS", "status": "Active"},
        {"_id": "u-super", "role": "ADMIN", "admin_role": "SUPER_ADMIN", "status": "Active"},
        {"_id": "u-susp", "role": "WORKER", "status": "Suspended"},
        {"_id": "u-bad", "role": "ROOT_MYSTERY", "status": "Active"},
    ]

    dry = seed_initial_grants(
        sample_users,
        grant_repo=grant_repo,
        version_repo=version_repo,
        dry_run=True,
    )
    assert dry.scanned_users == 5
    assert dry.created_grants == 3
    assert dry.skipped_inactive == 1
    assert dry.skipped_unknown_role == 1
    assert version_repo.get_policy_version() == 1

    first = seed_initial_grants(
        sample_users,
        grant_repo=grant_repo,
        version_repo=version_repo,
        dry_run=False,
    )
    assert first.created_grants == 3
    assert first.policy_version_after == 2

    second = seed_initial_grants(
        sample_users,
        grant_repo=grant_repo,
        version_repo=version_repo,
        dry_run=False,
    )
    assert second.created_grants == 0
    assert second.already_present == 3
    assert second.policy_version_after == 2


def test_resolver_thread_safe_concurrent_reads() -> None:
    from tests.contract.test_authz_repository_contracts import (
        InMemoryPolicyVersionRepository,
        InMemoryRoleGrantRepository,
    )

    grant_repo = InMemoryRoleGrantRepository()
    version_repo = InMemoryPolicyVersionRepository()
    grant_repo.create_grant(
        RoleGrantEntity(
            grant_id="g-conc-1",
            user_id="worker-1",
            effect=GrantEffect.ALLOW,
            role_id=RoleId.SUPPORT_ADMIN,
        )
    )
    resolver = PrincipalAuthorizationResolver(
        grant_repo=grant_repo,
        version_repo=version_repo,
    )
    doc = {"_id": "worker-1", "role": "WORKER", "status": "Active"}

    def _work(idx: int) -> bool:
        principal = resolver.resolve_principal("worker-1", user_doc=doc)
        return Permission.DISPUTE_MANAGE in effective_permissions_for_principal(principal)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_work, range(32)))

    assert all(results)
