"""FastAPI composition-root dependency providers for enterprise authorization (Task 017)."""

from __future__ import annotations

from functools import lru_cache
from typing import Callable, Optional, Sequence

from fastapi import Depends, Request
from pymongo.database import Database

from app.database import db as default_db
from app.database import db_manager as default_db_manager
from app.database import get_db
from app.database import users_collection as default_users_collection
from app.infrastructure.database.repositories import (
    MongoAuthzAuditRepository,
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
    MongoUserRepository,
)
from app.infrastructure.observability import AuthzAuditLogger, get_correlation_id
from app.modules.authorization import (
    AuthorizationPolicyEngine,
    Permission,
    PolicyContext,
    PolicyDecision,
    PolicyPrincipal,
    PolicyVersionedCache,
    PrincipalAuthorizationResolver,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
    effective_permissions_for_principal,
    effective_roles_for_principal,
)
from app.shared.context import ActorContext
from app.shared.errors import AuthorizationError
from app.utils import auth as auth_utils
from app.utils.auth import get_current_user


@lru_cache(maxsize=1)
def get_authorization_engine() -> AuthorizationPolicyEngine:
    """Provide the shared stateless fail-closed policy evaluation engine."""
    return AuthorizationPolicyEngine()


def get_authz_snapshot_cache(request: Optional[Request] = None) -> PolicyVersionedCache:
    """
    Resolve an app-scoped ``PolicyVersionedCache`` so isolated test apps never
    share cached snapshots while production instances reuse the in-process cache.
    """
    app_obj = getattr(request, "app", None)
    state_obj = getattr(app_obj, "state", None)
    if state_obj is not None:
        existing = getattr(state_obj, "authz_snapshot_cache", None)
        if isinstance(existing, PolicyVersionedCache):
            return existing
        cache: PolicyVersionedCache = PolicyVersionedCache(ttl_seconds=30.0, max_entries=2048)
        state_obj.authz_snapshot_cache = cache
        return cache
    return PolicyVersionedCache(ttl_seconds=30.0, max_entries=256)


def resolve_authz_db(db: Database = Depends(get_db)) -> Database:
    """
    Resolve active MongoDB database honoring FastAPI overrides first and falling
    back cleanly if test fixtures monkeypatched ``auth_utils.users_collection``.
    """
    if db == default_db and auth_utils.users_collection is not default_users_collection:
        monkeypatched_db = getattr(auth_utils.users_collection, "database", None)
        if monkeypatched_db is not None:
            return monkeypatched_db
    return db


def _fallback_state_db(db: Database, request: Optional[Request]) -> Database:
    if request is not None:
        overrides = getattr(getattr(request, "app", None), "dependency_overrides", {})
        if get_db not in overrides and (db == default_db):
            state = getattr(getattr(request, "app", None), "state", None)
            mgr = getattr(state, "db_manager", None)
            if mgr is not None and mgr is not default_db_manager:
                return mgr.get_database()
    return db


def get_authorization_resolver(
    request: Request,
    db: Database = Depends(resolve_authz_db),
) -> PrincipalAuthorizationResolver:
    """Build the request-scoped authorization resolver backed by Mongo repositories."""
    active_db = _fallback_state_db(db, request)
    return PrincipalAuthorizationResolver(
        grant_repo=MongoRoleGrantRepository(active_db),
        version_repo=MongoPolicyVersionRepository(active_db),
        user_repo=MongoUserRepository(active_db),
        cache=get_authz_snapshot_cache(request),
    )


def get_authz_audit_logger(
    request: Request,
    db: Database = Depends(resolve_authz_db),
) -> AuthzAuditLogger:
    """Build the fail-safe, secret-redacting authorization audit logger."""
    return AuthzAuditLogger(MongoAuthzAuditRepository(_fallback_state_db(db, request)))


def get_policy_principal(
    request: Request,
    current_user: dict = Depends(get_current_user),
    resolver: PrincipalAuthorizationResolver = Depends(get_authorization_resolver),
) -> PolicyPrincipal:
    """Resolve authoritative ``PolicyPrincipal`` merging user fields and persistent grants."""
    user_id = str(current_user.get("_id") or "").strip()
    cid = get_correlation_id()
    recent_verified = bool(current_user.get("_recent_auth_verified", False))
    return resolver.resolve_principal(
        user_id,
        user_doc=current_user,
        recent_auth_verified=recent_verified,
        correlation_id=None if cid in ("", "-") else cid,
    )


def enrich_actor_context(
    current_user: dict,
    principal: PolicyPrincipal,
) -> ActorContext:
    """Build backward-compatible ``ActorContext`` enriched with resolved permissions."""
    perms = tuple(sorted(p.value for p in effective_permissions_for_principal(principal)))
    resolved_roles = tuple(r.value for r in effective_roles_for_principal(principal))
    return ActorContext(
        user_id=str(current_user.get("_id") or ""),
        role=str(current_user.get("role") or "CLIENT"),
        email=current_user.get("email"),
        status=str(current_user.get("status") or "Active"),
        admin_role=current_user.get("admin_role"),
        roles=resolved_roles,
        permissions=perms,
        policy_version=principal.policy_version,
        recent_auth_verified=principal.recent_auth_verified,
    )


def authorize_with_facts(
    *,
    engine: AuthorizationPolicyEngine,
    audit_logger: AuthzAuditLogger,
    principal: PolicyPrincipal,
    permission: Permission,
    relationship: RelationshipPredicate = RelationshipPredicate.ANY,
    facts: Optional[ResourceFacts] = None,
    resource_type: Optional[ResourceType] = None,
    request: Optional[Request] = None,
) -> PolicyDecision:
    """Evaluate a permission + resource-fact check, audit denials, and raise HTTP 403 on deny."""
    decision = engine.evaluate(
        principal,
        PolicyContext(
            permission=permission,
            relationship=relationship,
            facts=facts,
        ),
    )
    resolved_resource_type = resource_type or (facts.resource_type if facts is not None else None)
    metadata = (
        {"method": request.method, "path": str(request.url.path)}
        if request is not None
        else {}
    )
    audit_logger.log_decision(
        decision,
        resource_type=resolved_resource_type,
        resource_id=facts.resource_id if facts is not None else None,
        target_user_id=facts.target_user_id if facts is not None else None,
        metadata=metadata,
    )
    if not decision.allowed:
        raise AuthorizationError(decision.detail)
    return decision


def require_permission(
    permission: Permission,
    *,
    relationship: RelationshipPredicate = RelationshipPredicate.ANY,
    resource_type: Optional[ResourceType] = None,
) -> Callable[..., PolicyDecision]:
    """Return a FastAPI dependency enforcing a canonical permission fail-closed."""

    def _dependency(
        request: Request,
        principal: PolicyPrincipal = Depends(get_policy_principal),
        engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
        audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    ) -> PolicyDecision:
        return authorize_with_facts(
            engine=engine,
            audit_logger=audit_logger,
            principal=principal,
            permission=permission,
            relationship=relationship,
            resource_type=resource_type,
            request=request,
        )

    return _dependency


def require_any_permission(
    permissions: Sequence[Permission],
    *,
    relationship: RelationshipPredicate = RelationshipPredicate.ANY,
    resource_type: Optional[ResourceType] = None,
) -> Callable[..., PolicyDecision]:
    """Return a FastAPI dependency allowing access when any specified permission succeeds."""
    permission_tuple = tuple(permissions)

    def _dependency(
        request: Request,
        principal: PolicyPrincipal = Depends(get_policy_principal),
        engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
        audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    ) -> PolicyDecision:
        contexts = tuple(
            PolicyContext(permission=perm, relationship=relationship)
            for perm in permission_tuple
        )
        decision = engine.evaluate_any(principal, contexts)
        audit_logger.log_decision(
            decision,
            resource_type=resource_type,
            metadata={"method": request.method, "path": str(request.url.path)},
        )
        if not decision.allowed:
            raise AuthorizationError(decision.detail)
        return decision

    return _dependency
