"""Pure grant, admin-role mutation, and bootstrap safety invariants (Task 011)."""

from __future__ import annotations

from typing import Optional, Sequence

from app.modules.authorization.catalog import (
    ROLE_CATALOG,
    RoleId,
    permissions_for_roles,
)
from app.modules.authorization.domain import Permission, ResourceType
from app.modules.authorization.engine import (
    AuthorizationPolicyEngine,
    GrantEffect,
    PolicyContext,
    PolicyPrincipal,
)
from app.modules.authorization.repositories import RoleGrantEntity
from app.shared.errors import AuthorizationError, ConflictError, ValidationError

_POLICY_ENGINE = AuthorizationPolicyEngine()


def _role_rank(roles: Sequence[RoleId]) -> int:
    return max((ROLE_CATALOG[role].rank for role in roles if role in ROLE_CATALOG), default=0)


def _assert_actor_can_manage(
    actor: Optional[PolicyPrincipal],
    *,
    target_user_id: Optional[str],
    required_permission: Permission,
) -> tuple[str, str, int, bool]:
    _POLICY_ENGINE.enforce(actor, PolicyContext(permission=required_permission))
    if actor is None or not str(actor.user_id or "").strip():
        raise AuthorizationError("Authenticated actor is required")

    actor_id = str(actor.user_id).strip()
    target_id = str(target_user_id or "").strip()
    if not target_id:
        raise ValidationError("Target user identifier must be a non-empty string")
    if actor_id == target_id:
        raise AuthorizationError("Administrators cannot modify their own roles or grants")

    actor_roles = list(actor.roles)
    return (
        actor_id,
        target_id,
        _role_rank(actor_roles),
        RoleId.SUPER_ADMIN in actor.roles,
    )


def assert_not_last_active_super_admin(
    target_roles: Sequence[RoleId],
    active_super_admin_count: int,
    *,
    action_label: str = "remove or deactivate",
) -> None:
    """Prevent revoking, demoting, or disabling the last active ``SUPER_ADMIN`` account."""
    if RoleId.SUPER_ADMIN in target_roles and active_super_admin_count <= 1:
        raise ConflictError(
            f"Cannot {action_label} the last active SUPER_ADMIN account"
        )


def validate_role_grant_request(
    *,
    actor: Optional[PolicyPrincipal],
    target_user_id: Optional[str],
    target_current_roles: Sequence[RoleId],
    target_role: Optional[RoleId] = None,
    target_permissions: frozenset[Permission] = frozenset(),
    effect: GrantEffect = GrantEffect.ALLOW,
    active_super_admin_count: Optional[int] = None,
) -> None:
    """Validate grant creation rules preventing self-escalation and privilege ceiling bypass."""
    _, _, actor_rank, actor_is_super_admin = _assert_actor_can_manage(
        actor,
        target_user_id=target_user_id,
        required_permission=Permission.AUTHZ_POLICY_GRANT,
    )
    if target_role is None and not target_permissions:
        raise ValidationError("Grant request must specify target_role or target_permissions")

    target_rank = _role_rank(target_current_roles)
    if not actor_is_super_admin:
        if target_rank >= actor_rank:
            raise AuthorizationError(
                "Cannot modify authorization grants for an equal or higher-privileged user"
            )
        if effect == GrantEffect.ALLOW:
            if target_role is not None and ROLE_CATALOG[target_role].rank >= actor_rank:
                raise AuthorizationError(
                    f"Cannot grant role '{target_role.value}' at or above your privilege rank"
                )
            actor_perms = permissions_for_roles(actor.roles if actor else ())
            for perm in target_permissions:
                is_governance_perm = perm.value.startswith(
                    f"{ResourceType.ADMIN_ACCOUNT.value}:"
                ) or perm.value.startswith(f"{ResourceType.AUTHZ_POLICY.value}:")
                if is_governance_perm or perm not in actor_perms:
                    raise AuthorizationError(
                        f"Insufficient privilege to directly grant permission '{perm.value}'"
                    )

    if (
        effect == GrantEffect.DENY
        and active_super_admin_count is not None
        and target_role == RoleId.SUPER_ADMIN
    ):
        assert_not_last_active_super_admin(
            (RoleId.SUPER_ADMIN,),
            active_super_admin_count,
            action_label="deny",
        )


def validate_grant_revocation(
    *,
    actor: Optional[PolicyPrincipal],
    grant: RoleGrantEntity,
    target_current_roles: Sequence[RoleId],
    active_super_admin_count: int,
) -> None:
    """Validate grant revocation rules including anti-self-modification and last-admin lock."""
    _, _, actor_rank, actor_is_super_admin = _assert_actor_can_manage(
        actor,
        target_user_id=grant.user_id,
        required_permission=Permission.AUTHZ_POLICY_REVOKE,
    )
    if not actor_is_super_admin and _role_rank(target_current_roles) >= actor_rank:
        raise AuthorizationError(
            "Cannot revoke grants belonging to an equal or higher-privileged user"
        )
    if grant.effect == GrantEffect.ALLOW and grant.role_id == RoleId.SUPER_ADMIN:
        assert_not_last_active_super_admin(
            (RoleId.SUPER_ADMIN,),
            active_super_admin_count,
            action_label="revoke",
        )


def validate_admin_role_or_status_change(
    *,
    actor: Optional[PolicyPrincipal],
    target_user_id: Optional[str],
    target_current_roles: Sequence[RoleId],
    required_permission: Permission,
    active_super_admin_count: int,
    new_role: Optional[RoleId] = None,
    new_status: Optional[str] = None,
) -> None:
    """Validate administrative role updates or suspensions safely and fail-closed."""
    _, _, actor_rank, actor_is_super_admin = _assert_actor_can_manage(
        actor,
        target_user_id=target_user_id,
        required_permission=required_permission,
    )
    if not actor_is_super_admin:
        if _role_rank(target_current_roles) >= actor_rank:
            raise AuthorizationError(
                "Cannot modify an equal or higher-privileged administrator account"
            )
        if new_role is not None and ROLE_CATALOG[new_role].rank >= actor_rank:
            raise AuthorizationError(
                f"Cannot assign role '{new_role.value}' at or above your privilege rank"
            )

    removing_super_admin = (
        RoleId.SUPER_ADMIN in target_current_roles
        and new_role is not None
        and new_role != RoleId.SUPER_ADMIN
    )
    deactivating_account = (
        new_status is not None and str(new_status).strip().lower() != "active"
    )
    if removing_super_admin or deactivating_account:
        assert_not_last_active_super_admin(
            target_current_roles,
            active_super_admin_count,
            action_label="demote or suspend",
        )


def validate_bootstrap_super_admin_target(
    user_id: Optional[str],
    *,
    account_status: Optional[str],
) -> str:
    """Verify bootstrap target identifier and confirm account is active before seeding."""
    cleaned_id = str(user_id or "").strip()
    if not cleaned_id:
        raise ValidationError("Bootstrap SUPER_ADMIN user_id must be non-empty")
    if str(account_status or "").strip().lower() != "active":
        raise ConflictError("Cannot bootstrap SUPER_ADMIN grant onto an inactive account")
    return cleaned_id
