"""Unit tests for the pure RBAC/ABAC AuthorizationPolicyEngine (Task 008)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.authorization import (
    AuthorizationPolicyEngine,
    DecisionReason,
    ExplicitGrantRule,
    GrantEffect,
    GrantScope,
    Permission,
    PolicyContext,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    RoleId,
    ScopeType,
    TenantContext,
)
from app.shared.errors import AuthorizationError, ValidationError


def test_unauthenticated_and_inactive_principals_fail_closed() -> None:
    engine = AuthorizationPolicyEngine()
    ctx = PolicyContext(permission=Permission.TASK_LIST)

    for bad_principal in (
        None,
        PolicyPrincipal.anonymous(),
        PolicyPrincipal(user_id="   ", roles=(RoleId.ADMIN,)),
    ):
        decision = engine.evaluate(bad_principal, ctx)
        assert decision.allowed is False
        assert decision.reason == DecisionReason.DENIED_UNAUTHENTICATED
        with pytest.raises(AuthorizationError):
            engine.enforce(bad_principal, ctx)

    for status in ("Suspended", "Disabled", "banned", "  ", "Pending"):
        inactive = PolicyPrincipal(
            user_id="u-1",
            roles=(RoleId.SUPER_ADMIN,),
            account_status=status,
        )
        decision = engine.evaluate(inactive, ctx)
        assert decision.allowed is False
        assert decision.reason == DecisionReason.DENIED_INACTIVE_ACCOUNT


def test_explicit_deny_overrides_role_catalog_and_explicit_allow() -> None:
    engine = AuthorizationPolicyEngine()
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    principal = PolicyPrincipal(
        user_id="admin-1",
        roles=(RoleId.SUPER_ADMIN,),
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="grant-allow-1",
                effect=GrantEffect.ALLOW,
                permissions=frozenset({Permission.TASK_DELETE}),
            ),
            ExplicitGrantRule(
                grant_id="grant-deny-1",
                effect=GrantEffect.DENY,
                permissions=frozenset({Permission.TASK_DELETE}),
            ),
        ),
    )
    decision = engine.evaluate(
        principal,
        PolicyContext(permission=Permission.TASK_DELETE, now=now),
    )
    assert decision.allowed is False
    assert decision.reason == DecisionReason.DENIED_EXPLICIT_DENY
    assert decision.matched_grant_id == "grant-deny-1"


def test_time_bounded_and_revoked_grants_respect_effective_windows() -> None:
    engine = AuthorizationPolicyEngine()
    t0 = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)

    expired_or_revoked = PolicyPrincipal(
        user_id="user-1",
        roles=(RoleId.CLIENT,),
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="expired",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                expires_at=t0,
            ),
            ExplicitGrantRule(
                grant_id="revoked",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                revoked_at=t0 - timedelta(minutes=5),
            ),
            ExplicitGrantRule(
                grant_id="future",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                effective_from=t0 + timedelta(minutes=5),
            ),
        ),
    )
    denied = engine.evaluate(
        expired_or_revoked,
        PolicyContext(permission=Permission.DISPUTE_MANAGE, now=t0),
    )
    assert denied.allowed is False
    assert denied.reason == DecisionReason.DENIED_MISSING_PERMISSION

    active = PolicyPrincipal(
        user_id="user-1",
        roles=(RoleId.CLIENT,),
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="active-support",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                effective_from=t0 - timedelta(minutes=1),
                expires_at=t0 + timedelta(minutes=30),
            ),
        ),
    )
    allowed = engine.evaluate(
        active,
        PolicyContext(permission=Permission.DISPUTE_MANAGE, now=t0),
    )
    assert allowed.allowed is True
    assert allowed.reason == DecisionReason.ALLOWED_EXPLICIT_GRANT
    assert allowed.matched_grant_id == "active-support"
    assert allowed.matched_role == RoleId.SUPPORT_ADMIN


def test_relationship_ownership_and_scoped_grants_prevent_lateral_escalation() -> None:
    engine = AuthorizationPolicyEngine()
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)

    business = PolicyPrincipal.from_legacy_user(user_id="biz-1", role="BUSINESS")
    own_task = ResourceFacts(resource_id="t-1", owner_id="biz-1")
    other_task = ResourceFacts(resource_id="t-2", owner_id="client-9")

    assert (
        engine.enforce(
            business,
            PolicyContext(
                permission=Permission.TASK_UPDATE,
                relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
                facts=own_task,
                now=now,
            ),
        ).allowed
        is True
    )

    denied_idor = engine.evaluate(
        business,
        PolicyContext(
            permission=Permission.TASK_UPDATE,
            relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
            facts=other_task,
            now=now,
        ),
    )
    assert denied_idor.allowed is False
    assert denied_idor.reason == DecisionReason.DENIED_OWNERSHIP_REQUIRED

    resource_scoped_admin = PolicyPrincipal(
        user_id="helper-1",
        roles=(RoleId.CLIENT,),
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="task-1-only",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.ADMIN,
                scope=GrantScope(ScopeType.RESOURCE, "t-1"),
            ),
        ),
    )
    assert (
        engine.evaluate(
            resource_scoped_admin,
            PolicyContext(
                permission=Permission.TASK_DELETE,
                relationship=RelationshipPredicate.TASK_OWNER,
                facts=own_task,
                scope=GrantScope(ScopeType.RESOURCE, "t-2"),
                now=now,
            ),
        ).allowed
        is False
    )


def test_tenant_boundaries_fail_closed_unless_verified_and_matching() -> None:
    engine = AuthorizationPolicyEngine()
    actor = PolicyPrincipal(user_id="org-user", roles=(RoleId.BUSINESS,))

    unverified = engine.evaluate(
        actor,
        PolicyContext(
            permission=Permission.TASK_CREATE,
            scope=GrantScope(ScopeType.ORGANIZATION, "org-1"),
            tenant=TenantContext.unverified("org-1"),
        ),
    )
    assert unverified.allowed is False
    assert unverified.reason == DecisionReason.DENIED_TENANT_UNVERIFIED

    explicit_unverified_claim = engine.evaluate(
        actor,
        PolicyContext(
            permission=Permission.TASK_CREATE,
            tenant=TenantContext.unverified("org-1"),
        ),
    )
    assert explicit_unverified_claim.allowed is False
    assert explicit_unverified_claim.reason == DecisionReason.DENIED_TENANT_UNVERIFIED

    verified_ctx = PolicyContext(
        permission=Permission.TASK_CREATE,
        scope=GrantScope(ScopeType.ORGANIZATION, "org-1"),
        tenant=TenantContext.verified("org-1"),
    )
    assert engine.evaluate(actor, verified_ctx).allowed is True


def test_evaluate_any_and_rule_validation() -> None:
    engine = AuthorizationPolicyEngine()
    worker = PolicyPrincipal(user_id="w-1", roles=(RoleId.WORKER,))

    decision = engine.enforce_any(
        worker,
        (
            PolicyContext(permission=Permission.CLIENT_DASHBOARD_READ),
            PolicyContext(permission=Permission.WORKER_DASHBOARD_READ),
        ),
    )
    assert decision.allowed is True
    assert decision.matched_role == RoleId.WORKER

    with pytest.raises(ValidationError):
        ExplicitGrantRule(effect=GrantEffect.ALLOW)

    with pytest.raises(ValidationError):
        engine.evaluate_any(worker, ())
