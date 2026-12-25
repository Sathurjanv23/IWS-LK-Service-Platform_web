"""Pure fail-closed RBAC/ABAC policy evaluation engine for IWS.LK."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Sequence

from app.modules.authorization.catalog import (
    CATALOG_VERSION,
    ROLE_CATALOG,
    RoleId,
    normalize_legacy_roles,
)
from app.modules.authorization.domain import Permission
from app.modules.authorization.ownership import (
    RelationshipPredicate,
    ResourceFacts,
    satisfies_relationship,
)
from app.modules.authorization.scope import (
    GrantScope,
    ScopeType,
    TenantContext,
    assert_tenant_access_ready,
)
from app.shared.errors import AuthorizationError, ValidationError


def normalize_utc_timestamp(value: datetime) -> datetime:
    """Normalize naive datetimes to UTC so time comparisons never raise TypeError."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _clean_text(value: Optional[str]) -> Optional[str]:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class GrantEffect(str, Enum):
    """Supported policy effects for explicit role or permission grant rules."""

    ALLOW = "allow"
    DENY = "deny"


class DecisionReason(str, Enum):
    """Structured machine-readable reasons produced by policy evaluation."""

    ALLOWED_ROLE_CATALOG = "allowed_role_catalog"
    ALLOWED_EXPLICIT_GRANT = "allowed_explicit_grant"
    DENIED_UNAUTHENTICATED = "denied_unauthenticated"
    DENIED_INACTIVE_ACCOUNT = "denied_inactive_account"
    DENIED_EXPLICIT_DENY = "denied_explicit_deny"
    DENIED_TENANT_UNVERIFIED = "denied_tenant_unverified"
    DENIED_MISSING_PERMISSION = "denied_missing_permission"
    DENIED_OWNERSHIP_REQUIRED = "denied_ownership_required"


@dataclass(frozen=True)
class ExplicitGrantRule:
    """Scoped, time-bounded explicit ALLOW or DENY rule attached to a principal."""

    effect: GrantEffect = GrantEffect.ALLOW
    role_id: Optional[RoleId] = None
    permissions: frozenset[Permission] = frozenset()
    scope: GrantScope = field(default_factory=lambda: GrantScope(ScopeType.PLATFORM, "*"))
    grant_id: Optional[str] = None
    effective_from: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        if self.role_id is None and not self.permissions:
            raise ValidationError("ExplicitGrantRule requires either role_id or permissions")

    def is_active_at(self, now: datetime) -> bool:
        """Return ``True`` only when the grant has not been revoked and covers ``now``."""
        if self.revoked_at is not None:
            return False
        current = normalize_utc_timestamp(now)
        if self.effective_from is not None and current < normalize_utc_timestamp(self.effective_from):
            return False
        if self.expires_at is not None and current >= normalize_utc_timestamp(self.expires_at):
            return False
        return True

    def effective_permissions(self) -> frozenset[Permission]:
        """Return the union of role-derived and directly enumerated permissions."""
        if self.role_id is None:
            return self.permissions
        return ROLE_CATALOG[self.role_id].permissions | self.permissions


@dataclass(frozen=True)
class PolicyPrincipal:
    """Resolved authenticated actor state supplied to the pure policy engine."""

    user_id: Optional[str] = None
    roles: tuple[RoleId, ...] = ()
    account_status: str = "Active"
    is_authenticated: bool = True
    explicit_grants: tuple[ExplicitGrantRule, ...] = ()
    policy_version: int = 1
    recent_auth_verified: bool = False
    correlation_id: Optional[str] = None

    @classmethod
    def anonymous(cls, *, correlation_id: Optional[str] = None) -> PolicyPrincipal:
        """Construct an explicit unauthenticated principal that fails closed."""
        return cls(
            user_id=None,
            roles=(),
            account_status="Anonymous",
            is_authenticated=False,
            correlation_id=correlation_id,
        )

    @classmethod
    def from_legacy_user(
        cls,
        *,
        user_id: Optional[str],
        role: Optional[str],
        admin_role: Optional[str] = None,
        account_status: str = "Active",
        explicit_grants: tuple[ExplicitGrantRule, ...] = (),
        policy_version: int = 1,
        recent_auth_verified: bool = False,
        correlation_id: Optional[str] = None,
    ) -> PolicyPrincipal:
        """Build a principal from persisted ``users.role`` and ``users.admin_role`` values."""
        return cls(
            user_id=user_id,
            roles=normalize_legacy_roles(role, admin_role),
            account_status=account_status,
            is_authenticated=True,
            explicit_grants=explicit_grants,
            policy_version=policy_version,
            recent_auth_verified=recent_auth_verified,
            correlation_id=correlation_id,
        )


@dataclass(frozen=True)
class PolicyContext:
    """Request-level permission, relationship, scope, and tenant verification inputs."""

    permission: Permission
    relationship: RelationshipPredicate = RelationshipPredicate.ANY
    facts: Optional[ResourceFacts] = None
    scope: GrantScope = field(default_factory=lambda: GrantScope(ScopeType.PLATFORM, "*"))
    tenant: Optional[TenantContext] = None
    required_org_id: Optional[str] = None
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class PolicyDecision:
    """Immutable decision envelope returned by ``AuthorizationPolicyEngine``."""

    allowed: bool
    reason: DecisionReason
    permission: Permission
    detail: str
    relationship: RelationshipPredicate = RelationshipPredicate.ANY
    scope: GrantScope = field(default_factory=lambda: GrantScope(ScopeType.PLATFORM, "*"))
    matched_role: Optional[RoleId] = None
    matched_grant_id: Optional[str] = None
    principal_user_id: Optional[str] = None
    policy_version: Optional[int] = None
    catalog_version: str = CATALOG_VERSION


class AuthorizationPolicyEngine:
    """Fail-closed pure RBAC + explicit-grant + ownership + tenant policy evaluator."""

    def evaluate(
        self,
        principal: Optional[PolicyPrincipal],
        context: PolicyContext,
    ) -> PolicyDecision:
        """Evaluate access fail-closed and return a structured ``PolicyDecision``."""
        if principal is None or not principal.is_authenticated:
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_UNAUTHENTICATED,
                detail="Authentication is required to access this resource",
            )

        actor_id = _clean_text(principal.user_id)
        if actor_id is None:
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_UNAUTHENTICATED,
                detail="Authenticated principal is missing a valid user identifier",
            )

        normalized_status = str(principal.account_status or "").strip().lower()
        if normalized_status != "active":
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_INACTIVE_ACCOUNT,
                detail="Account is inactive or suspended",
                actor_id=actor_id,
            )

        tenant_error = self._validate_tenant_boundary(context)
        if tenant_error is not None:
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_TENANT_UNVERIFIED,
                detail=tenant_error,
                actor_id=actor_id,
            )

        deny_rule = self._first_matching_grant(
            principal=principal,
            context=context,
            effect=GrantEffect.DENY,
        )
        if deny_rule is not None:
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_EXPLICIT_DENY,
                detail=f"Access denied: explicit deny rule blocks '{context.permission.value}'",
                actor_id=actor_id,
                matched_grant_id=deny_rule.grant_id,
            )

        matched_role = self._find_catalog_role_for_permission(principal.roles, context.permission)
        allow_rule = self._first_matching_grant(
            principal=principal,
            context=context,
            effect=GrantEffect.ALLOW,
        )

        if matched_role is None and allow_rule is None:
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_MISSING_PERMISSION,
                detail=f"Access denied: insufficient permissions (requires '{context.permission.value}')",
                actor_id=actor_id,
            )

        is_admin = self._has_platform_admin_status(principal, context.now)
        if not satisfies_relationship(
            context.relationship,
            actor_id=actor_id,
            facts=context.facts,
            is_admin=is_admin,
        ):
            return self._deny(
                principal=principal,
                context=context,
                reason=DecisionReason.DENIED_OWNERSHIP_REQUIRED,
                detail="Access denied: you do not own or participate in this resource",
                actor_id=actor_id,
            )

        if matched_role is not None:
            return PolicyDecision(
                allowed=True,
                reason=DecisionReason.ALLOWED_ROLE_CATALOG,
                permission=context.permission,
                detail=f"Allowed by role '{matched_role.value}'",
                relationship=context.relationship,
                scope=context.scope,
                matched_role=matched_role,
                principal_user_id=actor_id,
                policy_version=principal.policy_version,
            )

        if allow_rule is not None:
            return PolicyDecision(
                allowed=True,
                reason=DecisionReason.ALLOWED_EXPLICIT_GRANT,
                permission=context.permission,
                detail=f"Allowed by explicit grant '{allow_rule.grant_id or 'unnamed'}'",
                relationship=context.relationship,
                scope=context.scope,
                matched_role=allow_rule.role_id,
                matched_grant_id=allow_rule.grant_id,
                principal_user_id=actor_id,
                policy_version=principal.policy_version,
            )

        return self._deny(
            principal=principal,
            context=context,
            reason=DecisionReason.DENIED_MISSING_PERMISSION,
            detail=f"Insufficient permissions: requires '{context.permission.value}'",
            actor_id=actor_id,
        )

    def evaluate_any(
        self,
        principal: Optional[PolicyPrincipal],
        contexts: Sequence[PolicyContext],
    ) -> PolicyDecision:
        """Evaluate multiple acceptable policy contexts and return first allow or strongest deny."""
        if not contexts:
            raise ValidationError("evaluate_any requires at least one PolicyContext")
        last_denial: Optional[PolicyDecision] = None
        for ctx in contexts:
            decision = self.evaluate(principal, ctx)
            if decision.allowed:
                return decision
            last_denial = decision
        if last_denial is None:
            raise ValidationError("evaluate_any requires at least one PolicyContext")
        return last_denial

    def enforce(
        self,
        principal: Optional[PolicyPrincipal],
        context: PolicyContext,
    ) -> PolicyDecision:
        """Evaluate policy and raise ``AuthorizationError`` (HTTP 403) when denied."""
        decision = self.evaluate(principal, context)
        if not decision.allowed:
            raise AuthorizationError(decision.detail)
        return decision

    def enforce_any(
        self,
        principal: Optional[PolicyPrincipal],
        contexts: Sequence[PolicyContext],
    ) -> PolicyDecision:
        """Evaluate multiple policy contexts and raise ``AuthorizationError`` when all deny."""
        decision = self.evaluate_any(principal, contexts)
        if not decision.allowed:
            raise AuthorizationError(decision.detail)
        return decision

    @staticmethod
    def _validate_tenant_boundary(context: PolicyContext) -> Optional[str]:
        facts_org = context.facts.organization_id if context.facts is not None else None
        scope_org = (
            context.scope.scope_id
            if context.scope.scope_type == ScopeType.ORGANIZATION
            else None
        )
        req_org = _clean_text(context.required_org_id)

        distinct_orgs = {org for org in (req_org, facts_org, scope_org) if org is not None}
        if len(distinct_orgs) > 1:
            return "Cross-organization scope mismatch denied"

        target_org = next(iter(distinct_orgs), None)
        if (
            target_org is not None
            or context.scope.scope_type == ScopeType.ORGANIZATION
            or context.tenant is not None
        ):
            try:
                assert_tenant_access_ready(context.tenant, required_org_id=target_org)
            except AuthorizationError as exc:
                return exc.message
        return None

    @staticmethod
    def _first_matching_grant(
        *,
        principal: PolicyPrincipal,
        context: PolicyContext,
        effect: GrantEffect,
    ) -> Optional[ExplicitGrantRule]:
        for rule in principal.explicit_grants:
            if rule.effect != effect:
                continue
            if not rule.is_active_at(context.now):
                continue
            if context.permission not in rule.effective_permissions():
                continue
            if rule.scope.matches(context.scope):
                return rule
        return None

    @staticmethod
    def _find_catalog_role_for_permission(
        roles: tuple[RoleId, ...],
        permission: Permission,
    ) -> Optional[RoleId]:
        for role_id in roles:
            definition = ROLE_CATALOG.get(role_id)
            if definition is not None and permission in definition.permissions:
                return role_id
        return None

    @staticmethod
    def _has_platform_admin_status(principal: PolicyPrincipal, now: datetime) -> bool:
        if any(
            ROLE_CATALOG[role_id].is_admin
            for role_id in principal.roles
            if role_id in ROLE_CATALOG
        ):
            return True
        return any(
            rule.effect == GrantEffect.ALLOW
            and rule.is_active_at(now)
            and rule.scope.scope_type == ScopeType.PLATFORM
            and rule.role_id is not None
            and ROLE_CATALOG[rule.role_id].is_admin
            for rule in principal.explicit_grants
        )

    @staticmethod
    def _deny(
        *,
        principal: Optional[PolicyPrincipal],
        context: PolicyContext,
        reason: DecisionReason,
        detail: str,
        actor_id: Optional[str] = None,
        matched_grant_id: Optional[str] = None,
    ) -> PolicyDecision:
        return PolicyDecision(
            allowed=False,
            reason=reason,
            permission=context.permission,
            detail=detail,
            relationship=context.relationship,
            scope=context.scope,
            matched_grant_id=matched_grant_id,
            principal_user_id=actor_id,
            policy_version=principal.policy_version if principal is not None else None,
        )
