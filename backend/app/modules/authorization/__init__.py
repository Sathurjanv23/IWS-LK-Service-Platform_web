"""Pure Enterprise Authorization & Permission Management domain module."""

from app.modules.authorization.catalog import (
    CATALOG_VERSION,
    ROLE_CATALOG,
    RoleDefinition,
    RoleId,
    get_role_definition,
    normalize_legacy_roles,
    parse_role_id,
    permissions_for_roles,
)
from app.modules.authorization.domain import (
    PERMISSION_CATALOG,
    Permission,
    PermissionAction,
    PermissionDescriptor,
    ResourceType,
    format_permission,
    parse_permission,
)
from app.modules.authorization.scope import (
    GrantScope,
    ScopeType,
    TenantContext,
    TenantProofProvider,
    assert_tenant_access_ready,
)

__all__ = [
    "CATALOG_VERSION",
    "GrantScope",
    "PERMISSION_CATALOG",
    "Permission",
    "PermissionAction",
    "PermissionDescriptor",
    "ROLE_CATALOG",
    "ResourceType",
    "RoleDefinition",
    "RoleId",
    "ScopeType",
    "TenantContext",
    "TenantProofProvider",
    "assert_tenant_access_ready",
    "format_permission",
    "get_role_definition",
    "normalize_legacy_roles",
    "parse_permission",
    "parse_role_id",
    "permissions_for_roles",
]
