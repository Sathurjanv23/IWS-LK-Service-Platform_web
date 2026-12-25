"""Pure Enterprise Authorization & Permission Management domain module."""

from app.modules.authorization.domain import (
    PERMISSION_CATALOG,
    Permission,
    PermissionAction,
    PermissionDescriptor,
    ResourceType,
    format_permission,
    parse_permission,
)

__all__ = [
    "PERMISSION_CATALOG",
    "Permission",
    "PermissionAction",
    "PermissionDescriptor",
    "ResourceType",
    "format_permission",
    "parse_permission",
]
