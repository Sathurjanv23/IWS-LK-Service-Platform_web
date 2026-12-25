"""Unit tests for canonical resource, action, and permission taxonomy invariants."""

import pytest
from app.modules.authorization import (
    PERMISSION_CATALOG,
    Permission,
    PermissionAction,
    ResourceType,
    format_permission,
    parse_permission,
)
from app.shared.errors import ValidationError


@pytest.mark.unit
def test_all_permissions_follow_unique_resource_action_taxonomy():
    seen_values: set[str] = set()
    for perm in Permission:
        assert ":" in perm.value
        assert perm.value not in seen_values
        seen_values.add(perm.value)

        desc = PERMISSION_CATALOG[perm]
        assert isinstance(desc.resource, ResourceType)
        assert isinstance(desc.action, PermissionAction)
        assert format_permission(desc.resource, desc.action) == perm.value
        assert parse_permission(f"  {perm.value.upper()} ") is perm


@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_input",
    [
        "",
        "   ",
        "task",
        ":read",
        "task:",
        "task:read:extra",
        "TASK-INVALID",
        "task:nonexistent_action",
        "unknown_resource:read",
    ],
)
def test_parse_permission_rejects_malformed_or_unknown_identifiers(bad_input: str):
    with pytest.raises(ValidationError):
        parse_permission(bad_input)


@pytest.mark.unit
def test_permission_ownership_and_privilege_flags_are_classified():
    assert PERMISSION_CATALOG[Permission.INVOICE_READ].requires_resource_ownership is True
    assert PERMISSION_CATALOG[Permission.DISPUTE_CREATE].requires_resource_ownership is True
    assert PERMISSION_CATALOG[Permission.TASK_CREATE].requires_resource_ownership is False
    assert PERMISSION_CATALOG[Permission.AUTHZ_POLICY_GRANT].privileged is True
    assert PERMISSION_CATALOG[Permission.ADMIN_ACCOUNT_CREATE].privileged is True
    assert PERMISSION_CATALOG[Permission.PROFILE_READ].privileged is False
