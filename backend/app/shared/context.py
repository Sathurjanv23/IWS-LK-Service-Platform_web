"""Execution context contracts for correlation and authenticated actor propagation."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class CorrelationContext:
    correlation_id: str
    causation_id: Optional[str] = None


@dataclass(frozen=True)
class ActorContext:
    user_id: str
    role: str
    email: Optional[str] = None
    status: str = "Active"
    admin_role: Optional[str] = None
    roles: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    policy_version: int = 1
    recent_auth_verified: bool = False

    @property
    def is_admin(self) -> bool:
        admin_roles = {"ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"}
        if any(r.upper() in admin_roles for r in self.roles):
            return True
        if self.admin_role and self.admin_role.upper() in admin_roles:
            return True
        return self.role.upper() in admin_roles

    def has_permission(self, permission: str) -> bool:
        """Return ``True`` when the actor holds the resolved canonical permission."""
        return permission in self.permissions
