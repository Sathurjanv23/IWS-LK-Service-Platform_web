"""Unit tests for tenant RBAC permissions, role matrix, explicit denies, and cross-tenant fail-closed enforcement."""

from datetime import datetime, timezone

import pytest
from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import ExplicitGrantRule, GrantEffect, PolicyPrincipal
from app.modules.authorization.scope import GrantScope, ScopeType, TenantContext
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.rbac import (
    evaluate_tenant_access,
    has_tenant_permission,
    require_tenant_permission,
)
from app.shared.errors import AuthorizationError


def _now() -> datetime:
    return datetime(2026, 12, 26, 13, 0, tzinfo=timezone.utc)


def _org(org_id: str = "org-1", status: OrganizationStatus = OrganizationStatus.ACTIVE) -> OrganizationEntity:
    ts = _now()
    return OrganizationEntity(
        organization_id=org_id,
        slug=f"slug-{org_id}",
        display_name="Org",
        legal_name="Org (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=status,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=ts,
        updated_at=ts,
    )


def _member(user_id: str, role: MemberRole, *, org_id: str = "org-1", status: MemberStatus = MemberStatus.ACTIVE) -> OrganizationMemberEntity:
    ts = _now()
    return OrganizationMemberEntity(
        member_id=f"mem-{user_id}-{org_id}",
        organization_id=org_id,
        user_id=user_id,
        role=role,
        status=status,
        joined_at=ts,
        updated_at=ts,
        join_method=JoinMethod.INVITATION,
    )


def test_tenant_role_hierarchy_across_org_permissions():
    assert has_tenant_permission(MemberRole.VIEWER, Permission.ORGANIZATION_READ)
    assert has_tenant_permission(MemberRole.VIEWER, Permission.ORGANIZATION_MEMBER_LIST)
    assert not has_tenant_permission(MemberRole.VIEWER, Permission.ORGANIZATION_INVITE_CREATE)
    assert not has_tenant_permission(MemberRole.MEMBER, Permission.ORGANIZATION_SETTINGS_UPDATE)
    assert has_tenant_permission(MemberRole.ADMIN, Permission.ORGANIZATION_SETTINGS_UPDATE)
    assert has_tenant_permission(MemberRole.ADMIN, Permission.ORGANIZATION_AUDIT_READ)
    assert not has_tenant_permission(MemberRole.ADMIN, Permission.ORGANIZATION_MEMBER_TRANSFER)
    assert has_tenant_permission(MemberRole.OWNER, Permission.ORGANIZATION_MEMBER_TRANSFER)
    assert has_tenant_permission(MemberRole.OWNER, Permission.ORGANIZATION_DELETE)


def test_cross_tenant_unverified_and_suspended_org_denials():
    org_a = _org("org-a")
    org_b = _org("org-b")
    ctx_a = TenantContext.verified("org-a")
    principal = PolicyPrincipal.from_legacy_user(user_id="u-owner", role="CLIENT")
    member_b = _member("u-owner", MemberRole.OWNER, org_id="org-b")

    # Membership from Org B rejected in Org A
    decision = evaluate_tenant_access(
        principal=principal,
        organization=org_a,
        membership=member_b,
        tenant_context=ctx_a,
        permission=Permission.ORGANIZATION_READ,
    )
    assert decision.allowed is False

    # Unverified tenant context rejected
    member_a = _member("u-owner", MemberRole.OWNER, org_id="org-a")
    with pytest.raises(AuthorizationError):
        require_tenant_permission(
            principal=principal,
            organization=org_a,
            membership=member_a,
            tenant_context=TenantContext.unverified("org-a"),
            permission=Permission.ORGANIZATION_READ,
        )

    # Suspended org denies settings update while still permitting read inspection and reactivation with flag
    susp_org = _org("org-a", status=OrganizationStatus.SUSPENDED)
    assert (
        evaluate_tenant_access(
            principal=principal,
            organization=susp_org,
            membership=member_a,
            tenant_context=ctx_a,
            permission=Permission.ORGANIZATION_READ,
        ).allowed
        is True
    )
    assert (
        evaluate_tenant_access(
            principal=principal,
            organization=susp_org,
            membership=member_a,
            tenant_context=ctx_a,
            permission=Permission.ORGANIZATION_SETTINGS_UPDATE,
        ).allowed
        is False
    )
    assert (
        evaluate_tenant_access(
            principal=principal,
            organization=susp_org,
            membership=member_a,
            tenant_context=ctx_a,
            permission=Permission.ORGANIZATION_ACTIVATE,
            allow_non_active_org=True,
        ).allowed
        is True
    )
    assert org_b.organization_id == "org-b"


def test_explicit_deny_overrides_org_membership_allow():
    org_a = _org("org-a")
    ctx_a = TenantContext.verified("org-a")
    deny = ExplicitGrantRule(
        grant_id="deny-export",
        effect=GrantEffect.DENY,
        permissions=frozenset({Permission.ORGANIZATION_EXPORT}),
        scope=GrantScope(ScopeType.ORGANIZATION, "org-a"),
    )
    principal = PolicyPrincipal.from_legacy_user(user_id="u-owner", role="CLIENT", explicit_grants=(deny,))
    member_a = _member("u-owner", MemberRole.OWNER, org_id="org-a")

    decision = evaluate_tenant_access(
        principal=principal,
        organization=org_a,
        membership=member_a,
        tenant_context=ctx_a,
        permission=Permission.ORGANIZATION_EXPORT,
    )
    assert decision.allowed is False
