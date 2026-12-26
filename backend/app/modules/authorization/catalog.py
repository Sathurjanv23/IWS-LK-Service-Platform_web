"""Versioned RBAC role catalog and legacy role/admin_role normalization rules."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.modules.authorization.domain import Permission
from app.shared.errors import ValidationError

CATALOG_VERSION: str = "2026-12-25.v1"


class RoleId(str, Enum):
    """Canonical platform roles in the IWS.LK authorization catalog."""

    CLIENT = "CLIENT"
    BUSINESS = "BUSINESS"
    WORKER = "WORKER"
    VERIFICATION_ADMIN = "VERIFICATION_ADMIN"
    SUPPORT_ADMIN = "SUPPORT_ADMIN"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"


@dataclass(frozen=True)
class RoleDefinition:
    """Immutable definition of a canonical platform role and its baseline permissions."""

    role_id: RoleId
    display_name: str
    rank: int
    is_admin: bool
    permissions: frozenset[Permission]
    description: str
    assignable_via_grant: bool = True


_COMMON_AUTHENTICATED_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.PROFILE_READ,
        Permission.PROFILE_UPDATE,
        Permission.PROFILE_PHOTO_MANAGE,
        Permission.TASK_LIST,
        Permission.TASK_READ,
        Permission.REVIEW_LIST,
        Permission.NOTIFICATION_READ,
        Permission.NOTIFICATION_UPDATE,
        Permission.FILE_READ,
        Permission.FILE_UPLOAD,
        Permission.AI_INSIGHT_READ,
    }
)

_CLIENT_MARKETPLACE_PERMISSIONS: frozenset[Permission] = _COMMON_AUTHENTICATED_PERMISSIONS | frozenset(
    {
        Permission.CLIENT_DASHBOARD_READ,
        Permission.TASK_CREATE,
        Permission.TASK_UPDATE,
        Permission.TASK_DELETE,
        Permission.TASK_CANCEL,
        Permission.TASK_ACCEPT,
        Permission.TASK_OTP_CREATE,
        Permission.APPLICATION_LIST,
        Permission.APPLICATION_ACCEPT,
        Permission.APPLICATION_REJECT,
        Permission.REVIEW_CREATE,
        Permission.REVIEW_READ,
        Permission.INVOICE_READ,
        Permission.CHAT_READ,
        Permission.CHAT_CREATE,
        Permission.DISPUTE_CREATE,
        Permission.DISPUTE_READ,
        Permission.AI_INSIGHT_CREATE,
        Permission.RECOMMENDATION_READ,
        Permission.ORGANIZATION_CREATE,
        Permission.ORGANIZATION_LIST,
        Permission.ORGANIZATION_INVITE_ACCEPT,
        Permission.ORGANIZATION_INVITE_REJECT,
    }
)

_WORKER_MARKETPLACE_PERMISSIONS: frozenset[Permission] = _COMMON_AUTHENTICATED_PERMISSIONS | frozenset(
    {
        Permission.WORKER_PROFILE_READ,
        Permission.WORKER_PROFILE_UPDATE,
        Permission.WORKER_DASHBOARD_READ,
        Permission.TASK_MANAGE,
        Permission.TASK_COMPLETE,
        Permission.TASK_OTP_VERIFY,
        Permission.APPLICATION_LIST,
        Permission.APPLICATION_APPLY,
        Permission.REVIEW_CREATE,
        Permission.REVIEW_READ,
        Permission.INVOICE_READ,
        Permission.CHAT_READ,
        Permission.CHAT_CREATE,
        Permission.DISPUTE_CREATE,
        Permission.DISPUTE_READ,
        Permission.RECOMMENDATION_READ,
        Permission.ORGANIZATION_CREATE,
        Permission.ORGANIZATION_LIST,
        Permission.ORGANIZATION_INVITE_ACCEPT,
        Permission.ORGANIZATION_INVITE_REJECT,
    }
)

_VERIFICATION_ADMIN_PERMISSIONS: frozenset[Permission] = _COMMON_AUTHENTICATED_PERMISSIONS | frozenset(
    {
        Permission.ADMIN_DASHBOARD_READ,
        Permission.USER_ACCOUNT_LIST,
        Permission.USER_ACCOUNT_READ,
        Permission.WORKER_PROFILE_READ,
        Permission.WORKER_PROFILE_VERIFY,
        Permission.AUDIT_LOG_READ,
    }
)

_SUPPORT_ADMIN_PERMISSIONS: frozenset[Permission] = _COMMON_AUTHENTICATED_PERMISSIONS | frozenset(
    {
        Permission.ADMIN_DASHBOARD_READ,
        Permission.USER_ACCOUNT_LIST,
        Permission.USER_ACCOUNT_READ,
        Permission.TASK_CANCEL,
        Permission.APPLICATION_LIST,
        Permission.REVIEW_READ,
        Permission.INVOICE_READ,
        Permission.DISPUTE_CREATE,
        Permission.DISPUTE_READ,
        Permission.DISPUTE_MANAGE,
        Permission.CHAT_READ,
        Permission.AUDIT_LOG_READ,
        Permission.ORGANIZATION_LIST,
        Permission.ORGANIZATION_READ,
    }
)

_OPERATIONS_ADMIN_PERMISSIONS: frozenset[Permission] = (
    _CLIENT_MARKETPLACE_PERMISSIONS
    | _WORKER_MARKETPLACE_PERMISSIONS
    | _VERIFICATION_ADMIN_PERMISSIONS
    | _SUPPORT_ADMIN_PERMISSIONS
    | frozenset(
        {
            Permission.CHAT_MANAGE,
            Permission.FILE_DELETE,
            Permission.USER_ACCOUNT_SUSPEND,
            Permission.USER_ACCOUNT_ACTIVATE,
            Permission.ADMIN_ACCOUNT_LIST,
            Permission.AUTHZ_POLICY_READ,
            Permission.SECURITY_AUDIT_READ,
            Permission.SYSTEM_DIAGNOSTIC_READ,
            Permission.ORGANIZATION_SUSPEND,
            Permission.ORGANIZATION_ACTIVATE,
            Permission.ORGANIZATION_AUDIT_READ,
        }
    )
)

ROLE_CATALOG: dict[RoleId, RoleDefinition] = {
    RoleId.CLIENT: RoleDefinition(
        role_id=RoleId.CLIENT,
        display_name="Client / Customer",
        rank=10,
        is_admin=False,
        permissions=_CLIENT_MARKETPLACE_PERMISSIONS,
        description="Posts tasks, hires workers, reviews completion, and manages own client workspace.",
    ),
    RoleId.BUSINESS: RoleDefinition(
        role_id=RoleId.BUSINESS,
        display_name="Business Client",
        rank=10,
        is_admin=False,
        permissions=_CLIENT_MARKETPLACE_PERMISSIONS,
        description="Business account preserving full client marketplace parity per ADR-013.",
    ),
    RoleId.WORKER: RoleDefinition(
        role_id=RoleId.WORKER,
        display_name="Service Provider / Worker",
        rank=10,
        is_admin=False,
        permissions=_WORKER_MARKETPLACE_PERMISSIONS,
        description="Manages trade profile, applies for tasks, updates progress, and verifies job completion.",
    ),
    RoleId.VERIFICATION_ADMIN: RoleDefinition(
        role_id=RoleId.VERIFICATION_ADMIN,
        display_name="Verification Administrator",
        rank=60,
        is_admin=True,
        permissions=_VERIFICATION_ADMIN_PERMISSIONS,
        description="Reviews worker identity/certificates without user suspension or admin escalation powers.",
    ),
    RoleId.SUPPORT_ADMIN: RoleDefinition(
        role_id=RoleId.SUPPORT_ADMIN,
        display_name="Support Administrator",
        rank=65,
        is_admin=True,
        permissions=_SUPPORT_ADMIN_PERMISSIONS,
        description="Handles customer disputes, task moderation, and operational support without admin management.",
    ),
    RoleId.ADMIN: RoleDefinition(
        role_id=RoleId.ADMIN,
        display_name="Operations Administrator",
        rank=80,
        is_admin=True,
        permissions=_OPERATIONS_ADMIN_PERMISSIONS,
        description="Manages platform operations, users, moderation, and security events without super-admin grants.",
    ),
    RoleId.SUPER_ADMIN: RoleDefinition(
        role_id=RoleId.SUPER_ADMIN,
        display_name="Super Administrator",
        rank=100,
        is_admin=True,
        permissions=frozenset(Permission),
        description="Full platform governance including admin roster management and authorization policy grants.",
    ),
}

_ADMIN_SUBROLES: dict[str, RoleId] = {
    RoleId.VERIFICATION_ADMIN.value: RoleId.VERIFICATION_ADMIN,
    RoleId.SUPPORT_ADMIN.value: RoleId.SUPPORT_ADMIN,
    RoleId.ADMIN.value: RoleId.ADMIN,
    RoleId.SUPER_ADMIN.value: RoleId.SUPER_ADMIN,
}

_DIRECT_ROLES: dict[str, RoleId] = {
    RoleId.CLIENT.value: RoleId.CLIENT,
    RoleId.BUSINESS.value: RoleId.BUSINESS,
    RoleId.WORKER.value: RoleId.WORKER,
    RoleId.VERIFICATION_ADMIN.value: RoleId.VERIFICATION_ADMIN,
    RoleId.SUPPORT_ADMIN.value: RoleId.SUPPORT_ADMIN,
    RoleId.SUPER_ADMIN.value: RoleId.SUPER_ADMIN,
}


def parse_role_id(raw: str) -> RoleId:
    """Validate and parse a canonical role identifier."""
    cleaned = str(raw or "").strip().upper()
    try:
        return RoleId(cleaned)
    except ValueError as exc:
        raise ValidationError(f"Unknown role identifier: '{raw}'") from exc


def get_role_definition(role_id: RoleId | str) -> RoleDefinition:
    """Return the immutable ``RoleDefinition`` for a ``RoleId`` or canonical role string."""
    resolved = role_id if isinstance(role_id, RoleId) else parse_role_id(role_id)
    return ROLE_CATALOG[resolved]


def normalize_legacy_roles(
    role: str | None,
    admin_role: str | None = None,
) -> tuple[RoleId, ...]:
    """
    Reconcile legacy ``users.role`` and ``users.admin_role`` into canonical ``RoleId`` values.

    Fails closed (returns an empty tuple) on empty or unrecognized role strings so
    untrusted or corrupt role metadata never receives implicit access.
    """
    base = str(role or "").strip().upper()
    sub = str(admin_role or "").strip().upper()

    if not base:
        return ()

    if base == RoleId.ADMIN.value:
        if not sub:
            return (RoleId.ADMIN,)
        resolved_sub = _ADMIN_SUBROLES.get(sub)
        return (resolved_sub,) if resolved_sub is not None else ()

    resolved_direct = _DIRECT_ROLES.get(base)
    return (resolved_direct,) if resolved_direct is not None else ()


def permissions_for_roles(roles: tuple[RoleId, ...] | list[RoleId] | set[RoleId]) -> frozenset[Permission]:
    """Compute the union of static catalog permissions across a collection of roles."""
    perms: set[Permission] = set()
    for role in roles:
        perms.update(ROLE_CATALOG[role].permissions)
    return frozenset(perms)
