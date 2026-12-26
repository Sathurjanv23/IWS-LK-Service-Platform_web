"""Pure multi-tenant RBAC permission matrix and fail-closed tenant evaluator."""

from __future__ import annotations

from datetime import datetime, timezone

from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import (
    AuthorizationPolicyEngine,
    DecisionReason,
    ExplicitGrantRule,
    GrantEffect,
    PolicyContext,
    PolicyDecision,
    PolicyPrincipal,
)
from app.modules.authorization.ownership import RelationshipPredicate
from app.modules.authorization.scope import GrantScope, ScopeType, TenantContext
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus
from app.modules.organizations.membership import MemberRole, OrganizationMemberEntity
from app.shared.errors import AuthorizationError

_VIEWER_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.ORGANIZATION_READ,
        Permission.ORGANIZATION_SETTINGS_READ,
        Permission.ORGANIZATION_MEMBER_LIST,
        Permission.ORGANIZATION_INVITE_LIST,
    }
)

_MEMBER_PERMISSIONS: frozenset[Permission] = _VIEWER_PERMISSIONS | frozenset(
    {
        Permission.TASK_CREATE,
        Permission.TASK_READ,
        Permission.TASK_LIST,
        Permission.TASK_UPDATE,
        Permission.FILE_READ,
        Permission.FILE_UPLOAD,
    }
)

_ORG_ADMIN_PERMISSIONS: frozenset[Permission] = _MEMBER_PERMISSIONS | frozenset(
    {
        Permission.ORGANIZATION_UPDATE,
        Permission.ORGANIZATION_EXPORT,
        Permission.ORGANIZATION_SETTINGS_UPDATE,
        Permission.ORGANIZATION_MEMBER_UPDATE,
        Permission.ORGANIZATION_MEMBER_DELETE,
        Permission.ORGANIZATION_INVITE_CREATE,
        Permission.ORGANIZATION_INVITE_REVOKE,
        Permission.ORGANIZATION_AUDIT_READ,
    }
)

_OWNER_PERMISSIONS: frozenset[Permission] = _ORG_ADMIN_PERMISSIONS | frozenset(
    {
        Permission.ORGANIZATION_SUSPEND,
        Permission.ORGANIZATION_ACTIVATE,
        Permission.ORGANIZATION_ARCHIVE,
        Permission.ORGANIZATION_DELETE,
        Permission.ORGANIZATION_MEMBER_TRANSFER,
    }
)

TENANT_ROLE_PERMISSIONS: dict[MemberRole, frozenset[Permission]] = {
    MemberRole.VIEWER: _VIEWER_PERMISSIONS,
    MemberRole.MEMBER: _MEMBER_PERMISSIONS,
    MemberRole.ADMIN: _ORG_ADMIN_PERMISSIONS,
    MemberRole.OWNER: _OWNER_PERMISSIONS,
}

_READ_ONLY_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.ORGANIZATION_READ,
        Permission.ORGANIZATION_SETTINGS_READ,
        Permission.ORGANIZATION_MEMBER_LIST,
        Permission.ORGANIZATION_INVITE_LIST,
        Permission.ORGANIZATION_AUDIT_READ,
        Permission.ORGANIZATION_EXPORT,
    }
)


def permissions_for_member_role(role: MemberRole) -> frozenset[Permission]:
    """Return immutable permission set for an intra-tenant MemberRole."""
    return TENANT_ROLE_PERMISSIONS[role]


def has_tenant_permission(role: MemberRole, permission: Permission) -> bool:
    """Return True if a tenant role holds the requested permission."""
    return permission in TENANT_ROLE_PERMISSIONS[role]


def evaluate_tenant_access(
    *,
    principal: PolicyPrincipal | None,
    organization: OrganizationEntity,
    membership: OrganizationMemberEntity | None,
    tenant_context: TenantContext | None,
    permission: Permission,
    allow_non_active_org: bool = False,
    now: datetime | None = None,
) -> PolicyDecision:
    """Evaluate access for an organization resource with fail-closed tenant and membership checks."""
    eval_time = now or datetime.now(timezone.utc)
    org_scope = GrantScope(ScopeType.ORGANIZATION, organization.organization_id)

    if (
        tenant_context is None
        or not tenant_context.verified_by_server
        or tenant_context.organization_id != organization.organization_id
    ):
        return PolicyDecision(
            allowed=False,
            reason=DecisionReason.DENIED_TENANT_UNVERIFIED,
            permission=permission,
            detail="Verified active tenant context for target organization is required",
            scope=org_scope,
            principal_user_id=principal.user_id if principal else None,
            policy_version=principal.policy_version if principal else None,
        )

    if membership is None or membership.organization_id != organization.organization_id or not membership.is_active:
        return PolicyDecision(
            allowed=False,
            reason=DecisionReason.DENIED_TENANT_UNVERIFIED,
            permission=permission,
            detail="Cross-tenant or inactive organization membership denied",
            scope=org_scope,
            principal_user_id=principal.user_id if principal else None,
            policy_version=principal.policy_version if principal else None,
        )

    if principal is None or not principal.user_id or membership.user_id != principal.user_id.strip():
        return PolicyDecision(
            allowed=False,
            reason=DecisionReason.DENIED_TENANT_UNVERIFIED,
            permission=permission,
            detail="Membership does not belong to authenticated principal",
            scope=org_scope,
            principal_user_id=principal.user_id if principal else None,
            policy_version=principal.policy_version if principal else None,
        )

    if (
        organization.status != OrganizationStatus.ACTIVE
        and not allow_non_active_org
        and permission not in _READ_ONLY_PERMISSIONS
    ):
        return PolicyDecision(
            allowed=False,
            reason=DecisionReason.DENIED_MISSING_PERMISSION,
            permission=permission,
            detail=f"Organization '{organization.slug}' is '{organization.status.value}'",
            scope=org_scope,
            principal_user_id=principal.user_id,
            policy_version=principal.policy_version,
        )

    tenant_grant = ExplicitGrantRule(
        grant_id=f"tenant-member:{membership.member_id}",
        effect=GrantEffect.ALLOW,
        permissions=TENANT_ROLE_PERMISSIONS[membership.role],
        scope=org_scope,
    )
    scoped_principal = PolicyPrincipal(
        user_id=principal.user_id,
        roles=(),  # Tenant role governance is derived from verified org membership, not global platform roles
        account_status=principal.account_status,
        is_authenticated=principal.is_authenticated,
        explicit_grants=principal.explicit_grants + (tenant_grant,),
        policy_version=principal.policy_version,
        recent_auth_verified=principal.recent_auth_verified,
        correlation_id=principal.correlation_id,
    )
    engine = AuthorizationPolicyEngine()
    return engine.evaluate(
        scoped_principal,
        PolicyContext(
            permission=permission,
            relationship=RelationshipPredicate.ANY,
            scope=org_scope,
            tenant=tenant_context,
            required_org_id=organization.organization_id,
            now=eval_time,
        ),
    )


def require_tenant_permission(
    *,
    principal: PolicyPrincipal | None,
    organization: OrganizationEntity,
    membership: OrganizationMemberEntity | None,
    tenant_context: TenantContext | None,
    permission: Permission,
    allow_non_active_org: bool = False,
    now: datetime | None = None,
) -> PolicyDecision:
    """Evaluate tenant permission and raise AuthorizationError when denied."""
    decision = evaluate_tenant_access(
        principal=principal,
        organization=organization,
        membership=membership,
        tenant_context=tenant_context,
        permission=permission,
        allow_non_active_org=allow_non_active_org,
        now=now,
    )
    if not decision.allowed:
        raise AuthorizationError(decision.detail)
    return decision
