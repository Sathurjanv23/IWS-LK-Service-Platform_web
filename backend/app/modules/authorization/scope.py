"""Explicit authorization scope taxonomy and fail-closed tenant-readiness contracts."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Protocol, runtime_checkable

from app.shared.errors import AuthorizationError, ValidationError


class ScopeType(str, Enum):
    """Supported authorization grant and evaluation scopes per ADR-014."""

    PLATFORM = "platform"
    ORGANIZATION = "organization"
    SELF = "self"
    RESOURCE = "resource"


@dataclass(frozen=True)
class GrantScope:
    """Validated binding between a grant and its target boundary."""

    scope_type: ScopeType = ScopeType.PLATFORM
    scope_id: str = "*"

    def __post_init__(self) -> None:
        cleaned_id = str(self.scope_id or "").strip()
        if self.scope_type == ScopeType.PLATFORM:
            if cleaned_id not in ("", "*"):
                raise ValidationError("Platform scope must use wildcard scope_id '*'")
            object.__setattr__(self, "scope_id", "*")
            return

        if not cleaned_id:
            raise ValidationError(f"{self.scope_type.value} scope requires a non-empty scope_id")
        if self.scope_type == ScopeType.ORGANIZATION and cleaned_id == "*":
            raise ValidationError("Organization scope must bind to a specific organization identifier")
        object.__setattr__(self, "scope_id", cleaned_id)

    def matches(self, target: GrantScope) -> bool:
        """Return True strictly when this grant scope covers the target evaluation scope."""
        if self.scope_type != target.scope_type:
            return False
        if self.scope_type == ScopeType.PLATFORM:
            return True
        if self.scope_id == "*" and self.scope_type in (ScopeType.SELF, ScopeType.RESOURCE):
            return True
        return self.scope_id == target.scope_id


@dataclass(frozen=True)
class TenantContext:
    """
    Fail-closed server-derived organization context ahead of FEAT-006 memberships.

    Client-supplied headers or query parameters must never construct verified proof.
    """

    organization_id: Optional[str] = None
    verified_by_server: bool = False
    source: str = "unverified"

    @classmethod
    def unverified(cls, claimed_org_id: Optional[str] = None) -> TenantContext:
        cleaned = str(claimed_org_id or "").strip() or None
        return cls(organization_id=cleaned, verified_by_server=False, source="untrusted_claim")

    @classmethod
    def verified(cls, organization_id: str, *, source: str = "server_membership") -> TenantContext:
        cleaned = str(organization_id or "").strip()
        if not cleaned or cleaned == "*":
            raise ValidationError("Verified tenant context requires a concrete organization identifier")
        return cls(organization_id=cleaned, verified_by_server=True, source=source)


@runtime_checkable
class TenantProofProvider(Protocol):
    """Port reserved for FEAT-006 server-verified organization membership resolution."""

    def resolve_tenant_context(
        self,
        *,
        user_id: str,
        claimed_organization_id: Optional[str] = None,
    ) -> TenantContext: ...


def assert_tenant_access_ready(
    tenant: Optional[TenantContext],
    *,
    required_org_id: Optional[str] = None,
) -> str:
    """
    Fail closed unless ``tenant`` carries authoritative server verification for the target org.
    """
    if tenant is None or not tenant.verified_by_server:
        raise AuthorizationError("Organization membership proof is not verified")

    org_id = str(tenant.organization_id or "").strip()
    if not org_id or org_id == "*":
        raise AuthorizationError("Invalid verified organization scope")

    if required_org_id is not None and org_id != str(required_org_id).strip():
        raise AuthorizationError("Cross-organization scope mismatch denied")

    return org_id
