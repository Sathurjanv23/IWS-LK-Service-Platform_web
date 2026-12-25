"""Unit tests for grant, role/status mutation, and bootstrap safety invariants (Task 011)."""

from __future__ import annotations

import pytest
from app.modules.authorization import (
    ExplicitGrantRule,
    GrantEffect,
    Permission,
    PolicyPrincipal,
    RoleGrantEntity,
    RoleId,
    validate_admin_role_or_status_change,
    validate_bootstrap_super_admin_target,
    validate_grant_revocation,
    validate_role_grant_request,
)
from app.shared.errors import AuthorizationError, ConflictError, ValidationError


def test_self_modification_and_self_escalation_are_blocked() -> None:
    admin = PolicyPrincipal(user_id="admin-1", roles=(RoleId.ADMIN,))
    super_admin = PolicyPrincipal(user_id="super-1", roles=(RoleId.SUPER_ADMIN,))

    # Admin without AUTHZ_POLICY_GRANT fails closed
    with pytest.raises(AuthorizationError):
        validate_role_grant_request(
            actor=admin,
            target_user_id="worker-1",
            target_current_roles=(RoleId.WORKER,),
            target_role=RoleId.SUPPORT_ADMIN,
        )

    # Super admin cannot grant to or revoke from themselves
    with pytest.raises(AuthorizationError):
        validate_role_grant_request(
            actor=super_admin,
            target_user_id="super-1",
            target_current_roles=(RoleId.SUPER_ADMIN,),
            target_role=RoleId.ADMIN,
        )

    own_grant = RoleGrantEntity(
        grant_id="g-self",
        user_id="super-1",
        role_id=RoleId.SUPER_ADMIN,
    )
    with pytest.raises(AuthorizationError):
        validate_grant_revocation(
            actor=super_admin,
            grant=own_grant,
            target_current_roles=(RoleId.SUPER_ADMIN,),
            active_super_admin_count=2,
        )


def test_delegated_granter_cannot_exceed_rank_or_escalate_privileges() -> None:
    delegated_ops_admin = PolicyPrincipal(
        user_id="ops-1",
        roles=(RoleId.ADMIN,),
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="delegated-grant-power",
                effect=GrantEffect.ALLOW,
                permissions=frozenset({Permission.AUTHZ_POLICY_GRANT, Permission.AUTHZ_POLICY_REVOKE}),
            ),
        ),
    )

    # Permitted: ops admin (rank 80) granting lower rank SUPPORT_ADMIN (65) to CLIENT (10)
    validate_role_grant_request(
        actor=delegated_ops_admin,
        target_user_id="client-1",
        target_current_roles=(RoleId.CLIENT,),
        target_role=RoleId.SUPPORT_ADMIN,
    )

    # Blocked: granting equal rank ADMIN (80) or higher rank SUPER_ADMIN (100)
    for forbidden_role in (RoleId.ADMIN, RoleId.SUPER_ADMIN):
        with pytest.raises(AuthorizationError):
            validate_role_grant_request(
                actor=delegated_ops_admin,
                target_user_id="client-1",
                target_current_roles=(RoleId.CLIENT,),
                target_role=forbidden_role,
            )

    # Blocked: directly granting governance or unheld permissions
    with pytest.raises(AuthorizationError):
        validate_role_grant_request(
            actor=delegated_ops_admin,
            target_user_id="client-1",
            target_current_roles=(RoleId.CLIENT,),
            target_permissions=frozenset({Permission.ADMIN_ACCOUNT_CREATE}),
        )

    # Blocked: modifying equal-rank admin
    with pytest.raises(AuthorizationError):
        validate_role_grant_request(
            actor=delegated_ops_admin,
            target_user_id="ops-2",
            target_current_roles=(RoleId.ADMIN,),
            target_role=RoleId.VERIFICATION_ADMIN,
        )


def test_last_active_super_admin_cannot_be_revoked_demoted_or_suspended() -> None:
    super_admin = PolicyPrincipal(user_id="super-1", roles=(RoleId.SUPER_ADMIN,))
    target_grant = RoleGrantEntity(
        grant_id="g-super-2",
        user_id="super-2",
        role_id=RoleId.SUPER_ADMIN,
    )

    with pytest.raises(ConflictError):
        validate_grant_revocation(
            actor=super_admin,
            grant=target_grant,
            target_current_roles=(RoleId.SUPER_ADMIN,),
            active_super_admin_count=1,
        )

    with pytest.raises(ConflictError):
        validate_admin_role_or_status_change(
            actor=super_admin,
            target_user_id="super-2",
            target_current_roles=(RoleId.SUPER_ADMIN,),
            required_permission=Permission.ADMIN_ACCOUNT_SUSPEND,
            active_super_admin_count=1,
            new_status="Suspended",
        )

    with pytest.raises(ConflictError):
        validate_admin_role_or_status_change(
            actor=super_admin,
            target_user_id="super-2",
            target_current_roles=(RoleId.SUPER_ADMIN,),
            required_permission=Permission.ADMIN_ACCOUNT_UPDATE,
            active_super_admin_count=1,
            new_role=RoleId.ADMIN,
        )

    # Succeeds when >= 2 active SUPER_ADMIN accounts exist
    validate_grant_revocation(
        actor=super_admin,
        grant=target_grant,
        target_current_roles=(RoleId.SUPER_ADMIN,),
        active_super_admin_count=2,
    )


def test_bootstrap_super_admin_target_validation() -> None:
    assert validate_bootstrap_super_admin_target(" super-1 ", account_status="Active") == "super-1"
    with pytest.raises(ValidationError):
        validate_bootstrap_super_admin_target("   ", account_status="Active")
    with pytest.raises(ConflictError):
        validate_bootstrap_super_admin_target("super-1", account_status="Suspended")
