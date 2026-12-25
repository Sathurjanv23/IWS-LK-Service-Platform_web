"""Unit tests for versioned RoleCatalog, BUSINESS parity, and admin_role normalization."""

import pytest
from app.modules.authorization import (
    CATALOG_VERSION,
    ROLE_CATALOG,
    Permission,
    RoleId,
    get_role_definition,
    normalize_legacy_roles,
    parse_role_id,
    permissions_for_roles,
)
from app.shared.errors import ValidationError


@pytest.mark.unit
def test_role_catalog_version_and_strict_privilege_separation():
    assert CATALOG_VERSION.startswith("2026-12-")
    assert len(ROLE_CATALOG) == len(RoleId)

    # BUSINESS preserves complete marketplace parity with CLIENT per ADR-013
    assert get_role_definition(RoleId.BUSINESS).permissions == get_role_definition(RoleId.CLIENT).permissions
    assert Permission.TASK_CREATE in get_role_definition(RoleId.BUSINESS).permissions
    assert Permission.CLIENT_DASHBOARD_READ in get_role_definition(RoleId.BUSINESS).permissions

    # Workers can apply/complete jobs but never create/delete tasks or escalate to admin
    worker_perms = get_role_definition(RoleId.WORKER).permissions
    assert Permission.APPLICATION_APPLY in worker_perms
    assert Permission.TASK_CREATE not in worker_perms
    assert Permission.ADMIN_DASHBOARD_READ not in worker_perms

    # Sub-admins cannot escalate roles, invite admins, or manage authz policies
    for restricted in (RoleId.VERIFICATION_ADMIN, RoleId.SUPPORT_ADMIN):
        perms = get_role_definition(restricted).permissions
        assert Permission.ADMIN_DASHBOARD_READ in perms
        assert Permission.ADMIN_ACCOUNT_CREATE not in perms
        assert Permission.ADMIN_ACCOUNT_UPDATE not in perms
        assert Permission.AUTHZ_POLICY_GRANT not in perms
        assert Permission.SECURITY_AUDIT_READ not in perms
        assert Permission.SYSTEM_DIAGNOSTIC_READ not in perms

    # Standard ADMIN cannot grant authz policies, invite admins, or edit admin roles
    admin_perms = get_role_definition(RoleId.ADMIN).permissions
    assert Permission.SECURITY_AUDIT_READ in admin_perms
    assert Permission.ADMIN_ACCOUNT_CREATE not in admin_perms
    assert Permission.ADMIN_ACCOUNT_UPDATE not in admin_perms
    assert Permission.AUTHZ_POLICY_GRANT not in admin_perms

    # SUPER_ADMIN possesses the full permission universe
    assert get_role_definition(RoleId.SUPER_ADMIN).permissions == frozenset(Permission)


@pytest.mark.unit
def test_normalize_legacy_roles_and_fail_closed_unknown_inputs():
    assert normalize_legacy_roles("client") == (RoleId.CLIENT,)
    assert normalize_legacy_roles("business") == (RoleId.BUSINESS,)
    assert normalize_legacy_roles("worker") == (RoleId.WORKER,)
    assert normalize_legacy_roles("ADMIN", None) == (RoleId.ADMIN,)
    assert normalize_legacy_roles("ADMIN", "SUPER_ADMIN") == (RoleId.SUPER_ADMIN,)
    assert normalize_legacy_roles("ADMIN", "support_admin") == (RoleId.SUPPORT_ADMIN,)
    assert normalize_legacy_roles("ADMIN", "verification_admin") == (RoleId.VERIFICATION_ADMIN,)
    assert normalize_legacy_roles("SUPER_ADMIN") == (RoleId.SUPER_ADMIN,)

    # Corrupt/unrecognized role or sub-role values fail closed (never elevate silently)
    assert normalize_legacy_roles("") == ()
    assert normalize_legacy_roles(None) == ()
    assert normalize_legacy_roles("ROOT_GOD") == ()
    assert normalize_legacy_roles("ADMIN", "MODERATOR") == ()
    assert normalize_legacy_roles("ADMIN", "UNKNOWN_SUBROLE") == ()
    assert permissions_for_roles(()) == frozenset()


@pytest.mark.unit
def test_parse_role_id_rejects_unknown_roles():
    assert parse_role_id(" super_admin ") is RoleId.SUPER_ADMIN
    with pytest.raises(ValidationError):
        parse_role_id("MODERATOR")
