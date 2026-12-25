"""Principal authorization resolver, effective permissions projection, and initial grant seeding (Task 015)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Mapping, Optional, Protocol, runtime_checkable

from app.modules.authorization.cache import PolicyVersionedCache
from app.modules.authorization.catalog import (
    ROLE_CATALOG,
    RoleId,
    normalize_legacy_roles,
    permissions_for_roles,
)
from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import (
    GrantEffect,
    PolicyPrincipal,
    normalize_utc_timestamp,
)
from app.modules.authorization.grant_rules import validate_bootstrap_super_admin_target
from app.modules.authorization.repositories import (
    PolicyVersionRepository,
    RoleGrantEntity,
    RoleGrantRepository,
)
from app.modules.authorization.scope import GrantScope, ScopeType


@runtime_checkable
class AuthorizationUserLookup(Protocol):
    """Minimal user lookup contract needed by the authorization resolver."""

    def get_by_id(self, user_id: str) -> Optional[dict[str, Any]]: ...


@dataclass(frozen=True)
class _CachedSnapshot:
    role_signature: tuple[Optional[str], Optional[str], str]
    explicit_grants: tuple[Any, ...]


@dataclass(frozen=True)
class GrantSeedSummary:
    """Deterministic report returned by ``seed_initial_grants`` backfill runs."""

    scanned_users: int
    created_grants: int
    already_present: int
    skipped_inactive: int
    skipped_unknown_role: int
    policy_version_after: int
    dry_run: bool


def _extract_user_id(doc: Mapping[str, Any]) -> str:
    raw = doc.get("_id") or doc.get("user_id") or ""
    return str(raw).strip()


def _extract_signature(doc: Mapping[str, Any]) -> tuple[Optional[str], Optional[str], str]:
    raw_role = str(doc.get("role") or "").strip() or None
    raw_admin = str(doc.get("admin_role") or "").strip() or None
    raw_status = str(doc.get("status") or "Active").strip() or "Active"
    return (raw_role, raw_admin, raw_status)


def effective_roles_for_principal(
    principal: PolicyPrincipal,
    *,
    now: Optional[datetime] = None,
) -> tuple[RoleId, ...]:
    """Return canonical platform roles merging legacy roles and active PLATFORM ALLOW grants."""
    ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
    ordered: list[RoleId] = list(principal.roles)
    seen = set(ordered)

    for rule in principal.explicit_grants:
        if (
            rule.effect == GrantEffect.ALLOW
            and rule.scope.scope_type == ScopeType.PLATFORM
            and rule.role_id is not None
            and rule.is_active_at(ref_now)
            and rule.role_id not in seen
        ):
            ordered.append(rule.role_id)
            seen.add(rule.role_id)
    return tuple(ordered)


def effective_permissions_for_principal(
    principal: PolicyPrincipal,
    *,
    now: Optional[datetime] = None,
) -> frozenset[Permission]:
    """Compute effective platform permissions respecting active DENY precedence."""
    if not principal.is_authenticated or str(principal.account_status).strip().lower() != "active":
        return frozenset()

    ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
    allowed: set[Permission] = set(permissions_for_roles(principal.roles))
    denied: set[Permission] = set()

    for rule in principal.explicit_grants:
        if rule.scope.scope_type != ScopeType.PLATFORM or not rule.is_active_at(ref_now):
            continue
        if rule.effect == GrantEffect.ALLOW:
            allowed.update(rule.effective_permissions())
        elif rule.effect == GrantEffect.DENY:
            denied.update(rule.effective_permissions())

    return frozenset(allowed - denied)


class PrincipalAuthorizationResolver:
    """
    Merges legacy user `(role, admin_role, status)` with persistent `authz_role_grants`,
    backed by a `PolicyVersionedCache` that automatically invalidates when `policy_version`
    bumps or user role/status metadata changes.
    """

    def __init__(
        self,
        *,
        grant_repo: RoleGrantRepository,
        version_repo: PolicyVersionRepository,
        user_repo: Optional[AuthorizationUserLookup] = None,
        cache: Optional[PolicyVersionedCache[_CachedSnapshot]] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._grant_repo = grant_repo
        self._version_repo = version_repo
        self._user_repo = user_repo
        self._cache = cache or PolicyVersionedCache(ttl_seconds=30.0, max_entries=2048)
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def resolve_principal(
        self,
        user_id: Optional[str],
        *,
        user_doc: Optional[Mapping[str, Any]] = None,
        recent_auth_verified: bool = False,
        correlation_id: Optional[str] = None,
        bypass_cache: bool = False,
    ) -> PolicyPrincipal:
        """Resolve an authoritative ``PolicyPrincipal`` failing closed on missing/inactive state."""
        cleaned_uid = str(user_id or "").strip()
        if not cleaned_uid:
            return PolicyPrincipal.anonymous(correlation_id=correlation_id)

        authoritative_doc = user_doc
        if authoritative_doc is None and self._user_repo is not None:
            authoritative_doc = self._user_repo.get_by_id(cleaned_uid)

        if authoritative_doc is None:
            return PolicyPrincipal.anonymous(correlation_id=correlation_id)

        raw_role, raw_admin, raw_status = _extract_signature(authoritative_doc)
        base_roles = normalize_legacy_roles(raw_role, raw_admin)
        current_version = self._version_repo.get_policy_version()

        # Suspended or inactive accounts fail closed immediately without trusting cached grants
        if raw_status.lower() != "active":
            self._cache.invalidate_user(cleaned_uid)
            return PolicyPrincipal(
                user_id=cleaned_uid,
                roles=base_roles,
                account_status=raw_status,
                is_authenticated=True,
                explicit_grants=(),
                policy_version=current_version,
                recent_auth_verified=recent_auth_verified,
                correlation_id=correlation_id,
            )

        signature = (raw_role, raw_admin, raw_status)
        if not bypass_cache:
            cached = self._cache.get(cleaned_uid, expected_policy_version=current_version)
            if cached is not None and cached.role_signature == signature:
                return PolicyPrincipal(
                    user_id=cleaned_uid,
                    roles=base_roles,
                    account_status=raw_status,
                    is_authenticated=True,
                    explicit_grants=cached.explicit_grants,
                    policy_version=current_version,
                    recent_auth_verified=recent_auth_verified,
                    correlation_id=correlation_id,
                )

        ref_now = normalize_utc_timestamp(self._clock())
        grants = self._grant_repo.list_grants_for_user(
            cleaned_uid,
            include_inactive=False,
            now=ref_now,
        )
        rules = tuple(grant.to_rule() for grant in grants)
        self._cache.set(
            cleaned_uid,
            _CachedSnapshot(role_signature=signature, explicit_grants=rules),
            policy_version=current_version,
        )
        return PolicyPrincipal(
            user_id=cleaned_uid,
            roles=base_roles,
            account_status=raw_status,
            is_authenticated=True,
            explicit_grants=rules,
            policy_version=current_version,
            recent_auth_verified=recent_auth_verified,
            correlation_id=correlation_id,
        )

    def invalidate_user(self, user_id: str) -> None:
        """Evict cached grants for a specific user."""
        self._cache.invalidate_user(user_id)

    def invalidate_all(self) -> None:
        """Evict all cached authorization snapshots."""
        self._cache.invalidate_all()

    def cache_stats(self) -> dict[str, int]:
        """Return cache metrics for diagnostics."""
        return self._cache.stats()


def seed_initial_grants(
    users: Iterable[Mapping[str, Any]],
    *,
    grant_repo: RoleGrantRepository,
    version_repo: PolicyVersionRepository,
    actor_id: str = "system:seed",
    dry_run: bool = False,
    now: Optional[datetime] = None,
) -> GrantSeedSummary:
    """
    Idempotently backfill ``authz_role_grants`` from existing legacy ``users`` documents.

    Active users whose `(role, admin_role)` resolves to a canonical ``RoleId`` receive an
    idempotent PLATFORM ALLOW grant (`source="seed_backfill"`). Suspended/inactive and
    unknown-role accounts fail closed cleanly without receiving seed grants.
    """
    ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
    scanned = 0
    created = 0
    already_present = 0
    skipped_inactive = 0
    skipped_unknown = 0

    for doc in users:
        scanned += 1
        user_id = _extract_user_id(doc)
        if not user_id:
            skipped_unknown += 1
            continue

        raw_role, raw_admin, raw_status = _extract_signature(doc)
        if raw_status.lower() != "active":
            skipped_inactive += 1
            continue

        resolved_roles = normalize_legacy_roles(raw_role, raw_admin)
        if not resolved_roles:
            skipped_unknown += 1
            continue

        existing_grants = grant_repo.list_grants_for_user(
            user_id,
            include_inactive=False,
            now=ref_now,
        )
        for role_id in resolved_roles:
            if role_id == RoleId.SUPER_ADMIN:
                validate_bootstrap_super_admin_target(user_id, account_status=raw_status)
            already_has = any(
                g.effect == GrantEffect.ALLOW
                and g.role_id == role_id
                and g.scope.scope_type == ScopeType.PLATFORM
                for g in existing_grants
            )
            if already_has:
                already_present += 1
                continue

            if not dry_run:
                entity = RoleGrantEntity(
                    grant_id=f"seed:{user_id}:{role_id.value.lower()}",
                    user_id=user_id,
                    effect=GrantEffect.ALLOW,
                    role_id=role_id,
                    scope=GrantScope(ScopeType.PLATFORM, "*"),
                    granted_by=actor_id,
                    reason=f"Initial RBAC grant backfill for {ROLE_CATALOG[role_id].display_name}",
                    source="seed_backfill",
                    created_at=ref_now,
                )
                grant_repo.upsert_seed_grant(entity)
            created += 1

    if created > 0 and not dry_run:
        version_after = version_repo.bump_policy_version(
            updated_by=actor_id,
            reason=f"seed_initial_grants ({created} created)",
        )
    else:
        version_after = version_repo.get_policy_version()

    return GrantSeedSummary(
        scanned_users=scanned,
        created_grants=created,
        already_present=already_present,
        skipped_inactive=skipped_inactive,
        skipped_unknown_role=skipped_unknown,
        policy_version_after=version_after,
        dry_run=dry_run,
    )
