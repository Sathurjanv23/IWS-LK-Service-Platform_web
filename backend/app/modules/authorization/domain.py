"""Canonical resource, action, and permission taxonomy for IWS.LK RBAC."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from app.shared.errors import ValidationError

_CANONICAL_PERMISSION_RE = re.compile(r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$")


class ResourceType(str, Enum):
    """Domain resource identifiers governed by the authorization engine."""

    PROFILE = "profile"
    WORKER_PROFILE = "worker_profile"
    CLIENT_DASHBOARD = "client_dashboard"
    WORKER_DASHBOARD = "worker_dashboard"
    TASK = "task"
    TASK_OTP = "task_otp"
    DISPUTE = "dispute"
    APPLICATION = "application"
    REVIEW = "review"
    INVOICE = "invoice"
    CHAT = "chat"
    NOTIFICATION = "notification"
    FILE = "file"
    AI_INSIGHT = "ai_insight"
    RECOMMENDATION = "recommendation"
    USER_ACCOUNT = "user_account"
    ADMIN_ACCOUNT = "admin_account"
    ADMIN_DASHBOARD = "admin_dashboard"
    AUTHZ_POLICY = "authz_policy"
    AUDIT_LOG = "audit_log"
    SECURITY_AUDIT = "security_audit"
    SYSTEM_DIAGNOSTIC = "system_diagnostic"
    ORGANIZATION = "organization"
    ORGANIZATION_SETTINGS = "organization_settings"
    ORGANIZATION_MEMBER = "organization_member"
    ORGANIZATION_INVITE = "organization_invite"
    ORGANIZATION_AUDIT = "organization_audit"


class PermissionAction(str, Enum):
    """Normalized operations allowed within the resource taxonomy."""

    READ = "read"
    LIST = "list"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    MANAGE = "manage"
    CANCEL = "cancel"
    APPLY = "apply"
    ACCEPT = "accept"
    REJECT = "reject"
    COMPLETE = "complete"
    VERIFY = "verify"
    UPLOAD = "upload"
    GRANT = "grant"
    REVOKE = "revoke"
    SUSPEND = "suspend"
    ACTIVATE = "activate"
    TRANSFER = "transfer"
    ARCHIVE = "archive"
    EXPORT = "export"


class Permission(str, Enum):
    """Canonical ``resource:action`` permission identifiers."""

    PROFILE_READ = "profile:read"
    PROFILE_UPDATE = "profile:update"
    PROFILE_PHOTO_MANAGE = "profile:manage"

    WORKER_PROFILE_READ = "worker_profile:read"
    WORKER_PROFILE_UPDATE = "worker_profile:update"
    WORKER_PROFILE_VERIFY = "worker_profile:verify"
    WORKER_DASHBOARD_READ = "worker_dashboard:read"
    CLIENT_DASHBOARD_READ = "client_dashboard:read"

    TASK_LIST = "task:list"
    TASK_READ = "task:read"
    TASK_CREATE = "task:create"
    TASK_UPDATE = "task:update"
    TASK_DELETE = "task:delete"
    TASK_CANCEL = "task:cancel"
    TASK_MANAGE = "task:manage"
    TASK_COMPLETE = "task:complete"
    TASK_ACCEPT = "task:accept"

    TASK_OTP_CREATE = "task_otp:create"
    TASK_OTP_VERIFY = "task_otp:verify"

    DISPUTE_CREATE = "dispute:create"
    DISPUTE_READ = "dispute:read"
    DISPUTE_MANAGE = "dispute:manage"

    APPLICATION_LIST = "application:list"
    APPLICATION_APPLY = "application:apply"
    APPLICATION_ACCEPT = "application:accept"
    APPLICATION_REJECT = "application:reject"

    REVIEW_CREATE = "review:create"
    REVIEW_READ = "review:read"
    REVIEW_LIST = "review:list"

    INVOICE_READ = "invoice:read"

    CHAT_READ = "chat:read"
    CHAT_CREATE = "chat:create"
    CHAT_MANAGE = "chat:manage"

    NOTIFICATION_READ = "notification:read"
    NOTIFICATION_UPDATE = "notification:update"

    FILE_READ = "file:read"
    FILE_UPLOAD = "file:upload"
    FILE_DELETE = "file:delete"

    AI_INSIGHT_READ = "ai_insight:read"
    AI_INSIGHT_CREATE = "ai_insight:create"
    RECOMMENDATION_READ = "recommendation:read"

    USER_ACCOUNT_LIST = "user_account:list"
    USER_ACCOUNT_READ = "user_account:read"
    USER_ACCOUNT_SUSPEND = "user_account:suspend"
    USER_ACCOUNT_ACTIVATE = "user_account:activate"

    ADMIN_DASHBOARD_READ = "admin_dashboard:read"
    ADMIN_ACCOUNT_LIST = "admin_account:list"
    ADMIN_ACCOUNT_CREATE = "admin_account:create"
    ADMIN_ACCOUNT_UPDATE = "admin_account:update"
    ADMIN_ACCOUNT_SUSPEND = "admin_account:suspend"
    ADMIN_ACCOUNT_ACTIVATE = "admin_account:activate"

    AUTHZ_POLICY_READ = "authz_policy:read"
    AUTHZ_POLICY_GRANT = "authz_policy:grant"
    AUTHZ_POLICY_REVOKE = "authz_policy:revoke"
    AUTHZ_POLICY_MANAGE = "authz_policy:manage"

    AUDIT_LOG_READ = "audit_log:read"
    SECURITY_AUDIT_READ = "security_audit:read"
    SYSTEM_DIAGNOSTIC_READ = "system_diagnostic:read"

    ORGANIZATION_CREATE = "organization:create"
    ORGANIZATION_LIST = "organization:list"
    ORGANIZATION_READ = "organization:read"
    ORGANIZATION_UPDATE = "organization:update"
    ORGANIZATION_SUSPEND = "organization:suspend"
    ORGANIZATION_ACTIVATE = "organization:activate"
    ORGANIZATION_ARCHIVE = "organization:archive"
    ORGANIZATION_DELETE = "organization:delete"
    ORGANIZATION_EXPORT = "organization:export"

    ORGANIZATION_SETTINGS_READ = "organization_settings:read"
    ORGANIZATION_SETTINGS_UPDATE = "organization_settings:update"

    ORGANIZATION_MEMBER_LIST = "organization_member:list"
    ORGANIZATION_MEMBER_UPDATE = "organization_member:update"
    ORGANIZATION_MEMBER_DELETE = "organization_member:delete"
    ORGANIZATION_MEMBER_TRANSFER = "organization_member:transfer"

    ORGANIZATION_INVITE_LIST = "organization_invite:list"
    ORGANIZATION_INVITE_CREATE = "organization_invite:create"
    ORGANIZATION_INVITE_REVOKE = "organization_invite:revoke"
    ORGANIZATION_INVITE_ACCEPT = "organization_invite:accept"
    ORGANIZATION_INVITE_REJECT = "organization_invite:reject"

    ORGANIZATION_AUDIT_READ = "organization_audit:read"


@dataclass(frozen=True)
class PermissionDescriptor:
    """Metadata describing a permission's resource, action, and safety classification."""

    permission: Permission
    resource: ResourceType
    action: PermissionAction
    description: str
    requires_resource_ownership: bool = False
    privileged: bool = False


def format_permission(resource: ResourceType, action: PermissionAction) -> str:
    """Format a canonical ``resource:action`` permission string."""
    return f"{resource.value}:{action.value}"


def parse_permission(raw: str) -> Permission:
    """Validate and resolve a canonical permission string into a ``Permission`` enum."""
    cleaned = str(raw or "").strip().lower()
    if not _CANONICAL_PERMISSION_RE.match(cleaned):
        raise ValidationError(f"Malformed permission identifier: '{raw}'")
    try:
        return Permission(cleaned)
    except ValueError as exc:
        raise ValidationError(f"Unknown permission identifier: '{cleaned}'") from exc


def _build_descriptor(perm: Permission) -> PermissionDescriptor:
    resource_str, action_str = perm.value.split(":", 1)
    resource = ResourceType(resource_str)
    action = PermissionAction(action_str)
    ownership_resources = {
        ResourceType.TASK,
        ResourceType.TASK_OTP,
        ResourceType.DISPUTE,
        ResourceType.APPLICATION,
        ResourceType.REVIEW,
        ResourceType.INVOICE,
        ResourceType.CHAT,
        ResourceType.NOTIFICATION,
        ResourceType.FILE,
        ResourceType.ORGANIZATION,
        ResourceType.ORGANIZATION_SETTINGS,
        ResourceType.ORGANIZATION_MEMBER,
        ResourceType.ORGANIZATION_INVITE,
        ResourceType.ORGANIZATION_AUDIT,
    }
    privileged_resources = {
        ResourceType.USER_ACCOUNT,
        ResourceType.ADMIN_DASHBOARD,
        ResourceType.ADMIN_ACCOUNT,
        ResourceType.AUTHZ_POLICY,
        ResourceType.AUDIT_LOG,
        ResourceType.SECURITY_AUDIT,
        ResourceType.SYSTEM_DIAGNOSTIC,
    }
    return PermissionDescriptor(
        permission=perm,
        resource=resource,
        action=action,
        description=f"Allow {action.value} operations on {resource.value}",
        requires_resource_ownership=(
            resource in ownership_resources
            and perm
            not in {
                Permission.TASK_LIST,
                Permission.TASK_CREATE,
                Permission.REVIEW_LIST,
                Permission.ORGANIZATION_CREATE,
                Permission.ORGANIZATION_LIST,
                Permission.ORGANIZATION_INVITE_ACCEPT,
                Permission.ORGANIZATION_INVITE_REJECT,
            }
        ),
        privileged=(resource in privileged_resources or perm == Permission.WORKER_PROFILE_VERIFY),
    )


PERMISSION_CATALOG: dict[Permission, PermissionDescriptor] = {
    perm: _build_descriptor(perm) for perm in Permission
}
