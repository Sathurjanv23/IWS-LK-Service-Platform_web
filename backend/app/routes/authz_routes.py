"""Authenticated permission projection and admin authorization governance routes (Task 018)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.bootstrap.authz_providers import (
    get_authorization_resolver,
    get_authz_audit_logger,
    get_policy_principal,
    require_any_permission,
    require_permission,
    resolve_authz_db,
)
from app.infrastructure.database.repositories import (
    MongoAuthzAuditRepository,
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.infrastructure.observability import AuthzAuditLogger
from app.modules.authorization import (
    CATALOG_VERSION,
    PERMISSION_CATALOG,
    ROLE_CATALOG,
    AuthzAuditEventType,
    AuthzAuditQuery,
    GrantEffect,
    GrantScope,
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    PrincipalAuthorizationResolver,
    ResourceType,
    RoleGrantEntity,
    RoleId,
    ScopeType,
    effective_permissions_for_principal,
    effective_roles_for_principal,
    normalize_legacy_roles,
    parse_permission,
    parse_role_id,
    validate_grant_revocation,
    validate_role_grant_request,
)
from app.shared.errors import ConflictError, NotFoundError, ValidationError
from app.utils.auth import require_recent_auth

me_permissions_router = APIRouter(tags=["Authorization"])
admin_authz_router = APIRouter(prefix="/authz", tags=["Admin Authorization"])


class PermissionDescriptorResponse(BaseModel):
    permission: str
    resource: str
    action: str
    description: str
    requires_resource_ownership: bool
    privileged: bool


class RoleDefinitionResponse(BaseModel):
    role_id: str
    display_name: str
    rank: int
    is_admin: bool
    description: str
    assignable_via_grant: bool
    permissions: list[str]


class ScopedGrantSummaryResponse(BaseModel):
    grant_id: str
    effect: str
    role_id: Optional[str] = None
    permissions: list[str]
    scope_type: str
    scope_id: str
    expires_at: Optional[datetime] = None


class MePermissionsResponse(BaseModel):
    user_id: str
    roles: list[str]
    permissions: list[str]
    is_admin: bool
    catalog_version: str
    policy_version: int
    scoped_grants: list[ScopedGrantSummaryResponse]


class AuthzCatalogResponse(BaseModel):
    catalog_version: str
    policy_version: int
    roles: list[RoleDefinitionResponse]
    permissions: list[PermissionDescriptorResponse]


class RoleGrantResponse(BaseModel):
    grant_id: str
    user_id: str
    effect: str
    role_id: Optional[str] = None
    permissions: list[str]
    scope_type: str
    scope_id: str
    granted_by: Optional[str] = None
    reason: Optional[str] = None
    source: str
    created_at: datetime
    effective_from: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revoked_by: Optional[str] = None
    revocation_reason: Optional[str] = None
    catalog_version: str


class RoleGrantListResponse(BaseModel):
    items: list[RoleGrantResponse]
    total: int
    policy_version: int


class RoleGrantMutationResponse(BaseModel):
    grant: RoleGrantResponse
    policy_version: int


class UserAuthzSummaryResponse(BaseModel):
    user_id: str
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    legacy_role: Optional[str] = None
    legacy_admin_role: Optional[str] = None
    account_status: str
    effective_roles: list[str]
    effective_permissions: list[str]
    is_admin: bool
    policy_version: int
    grants: list[RoleGrantResponse]


class AuthzAuditListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    limit: int
    offset: int


class CreateRoleGrantSchema(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    effect: GrantEffect = GrantEffect.ALLOW
    role_id: Optional[str] = None
    permissions: list[str] = Field(default_factory=list)
    scope_type: ScopeType = ScopeType.PLATFORM
    scope_id: str = Field(default="*", max_length=128)
    reason: str = Field(..., min_length=3, max_length=250)
    effective_from: Optional[datetime] = None
    expires_at: Optional[datetime] = None


def _serialize_grant(grant: RoleGrantEntity) -> RoleGrantResponse:
    return RoleGrantResponse(
        grant_id=grant.grant_id,
        user_id=grant.user_id,
        effect=grant.effect.value,
        role_id=grant.role_id.value if grant.role_id else None,
        permissions=sorted(p.value for p in grant.permissions),
        scope_type=grant.scope_type.value,
        scope_id=grant.scope_id,
        granted_by=grant.granted_by,
        reason=grant.reason,
        source=grant.source,
        created_at=grant.created_at,
        effective_from=grant.effective_from,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        revoked_by=grant.revoked_by,
        revocation_reason=grant.revocation_reason,
        catalog_version=grant.catalog_version,
    )


def _find_user_doc(db: Database, user_id: str) -> Optional[dict[str, Any]]:
    cleaned = str(user_id or "").strip()
    if not cleaned:
        return None
    if ObjectId.is_valid(cleaned):
        doc = db["users"].find_one({"_id": ObjectId(cleaned)})
        if doc is not None:
            return doc
    return db["users"].find_one({"_id": cleaned})


def _count_active_super_admins(db: Database, grant_repo: MongoRoleGrantRepository) -> int:
    """Count distinct active accounts possessing SUPER_ADMIN via legacy role or active grant."""
    now = datetime.now(timezone.utc)
    super_admin_ids: set[str] = set()
    active_status_by_uid: dict[str, bool] = {}

    for user_doc in db["users"].find(
        {},
        {"_id": 1, "role": 1, "admin_role": 1, "status": 1},
    ):
        uid = str(user_doc.get("_id") or "").strip()
        if not uid:
            continue
        is_active = str(user_doc.get("status") or "").strip().lower() == "active"
        active_status_by_uid[uid] = is_active
        if is_active and RoleId.SUPER_ADMIN in normalize_legacy_roles(
            user_doc.get("role"),
            user_doc.get("admin_role"),
        ):
            super_admin_ids.add(uid)

    for grant in grant_repo.list_grants(
        role_id=RoleId.SUPER_ADMIN,
        effect=GrantEffect.ALLOW,
        include_inactive=False,
        now=now,
        limit=200,
    ):
        if grant.scope_type == ScopeType.PLATFORM and active_status_by_uid.get(grant.user_id, True):
            super_admin_ids.add(grant.user_id)

    for grant in grant_repo.list_grants(
        role_id=RoleId.SUPER_ADMIN,
        effect=GrantEffect.DENY,
        include_inactive=False,
        now=now,
        limit=200,
    ):
        if grant.scope_type == ScopeType.PLATFORM:
            super_admin_ids.discard(grant.user_id)

    return len(super_admin_ids)


@me_permissions_router.get("/me/permissions", response_model=MePermissionsResponse)
def get_my_permissions(
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.PROFILE_READ,
            resource_type=ResourceType.PROFILE,
        )
    ),
) -> MePermissionsResponse:
    """Return effective roles and canonical permissions for the signed-in user."""
    now = datetime.now(timezone.utc)
    roles = effective_roles_for_principal(principal, now=now)
    perms = effective_permissions_for_principal(principal, now=now)
    scoped: list[ScopedGrantSummaryResponse] = []
    for idx, rule in enumerate(principal.explicit_grants):
        if rule.scope.scope_type == ScopeType.PLATFORM or not rule.is_active_at(now):
            continue
        scoped.append(
            ScopedGrantSummaryResponse(
                grant_id=rule.grant_id or f"grant-{idx}",
                effect=rule.effect.value,
                role_id=rule.role_id.value if rule.role_id else None,
                permissions=sorted(p.value for p in rule.effective_permissions()),
                scope_type=rule.scope.scope_type.value,
                scope_id=rule.scope.scope_id,
                expires_at=rule.expires_at,
            )
        )

    return MePermissionsResponse(
        user_id=str(principal.user_id or ""),
        roles=[r.value for r in roles],
        permissions=sorted(p.value for p in perms),
        is_admin=any(ROLE_CATALOG[r].is_admin for r in roles if r in ROLE_CATALOG),
        catalog_version=CATALOG_VERSION,
        policy_version=principal.policy_version,
        scoped_grants=scoped,
    )


@admin_authz_router.get("/catalog", response_model=AuthzCatalogResponse)
def get_authz_catalog(
    db: Database = Depends(resolve_authz_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AUTHZ_POLICY_READ,
            resource_type=ResourceType.AUTHZ_POLICY,
        )
    ),
) -> AuthzCatalogResponse:
    """Return canonical platform role definitions and permission taxonomy metadata."""
    version_repo = MongoPolicyVersionRepository(db)
    role_items = [
        RoleDefinitionResponse(
            role_id=defn.role_id.value,
            display_name=defn.display_name,
            rank=defn.rank,
            is_admin=defn.is_admin,
            description=defn.description,
            assignable_via_grant=defn.assignable_via_grant,
            permissions=sorted(p.value for p in defn.permissions),
        )
        for defn in sorted(ROLE_CATALOG.values(), key=lambda item: item.rank)
    ]
    perm_items = [
        PermissionDescriptorResponse(
            permission=desc.permission.value,
            resource=desc.resource.value,
            action=desc.action.value,
            description=desc.description,
            requires_resource_ownership=desc.requires_resource_ownership,
            privileged=desc.privileged,
        )
        for desc in sorted(PERMISSION_CATALOG.values(), key=lambda item: item.permission.value)
    ]
    return AuthzCatalogResponse(
        catalog_version=CATALOG_VERSION,
        policy_version=version_repo.get_policy_version(),
        roles=role_items,
        permissions=perm_items,
    )


@admin_authz_router.get("/grants", response_model=RoleGrantListResponse)
def list_authz_grants(
    user_id: Optional[str] = Query(None, max_length=128),
    role_id: Optional[str] = Query(None, max_length=64),
    effect: Optional[GrantEffect] = Query(None),
    include_inactive: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    db: Database = Depends(resolve_authz_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AUTHZ_POLICY_READ,
            resource_type=ResourceType.AUTHZ_POLICY,
        )
    ),
) -> RoleGrantListResponse:
    """List persisted RBAC/ABAC grants with optional filtering."""
    parsed_role = parse_role_id(role_id) if role_id else None
    grant_repo = MongoRoleGrantRepository(db)
    version_repo = MongoPolicyVersionRepository(db)
    grants = grant_repo.list_grants(
        user_id=str(user_id).strip() if user_id else None,
        role_id=parsed_role,
        effect=effect,
        include_inactive=include_inactive,
        limit=limit,
    )
    return RoleGrantListResponse(
        items=[_serialize_grant(item) for item in grants],
        total=len(grants),
        policy_version=version_repo.get_policy_version(),
    )


@admin_authz_router.get("/users/{target_user_id}", response_model=UserAuthzSummaryResponse)
def get_user_authz_summary(
    target_user_id: str,
    db: Database = Depends(resolve_authz_db),
    resolver: PrincipalAuthorizationResolver = Depends(get_authorization_resolver),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AUTHZ_POLICY_READ,
            resource_type=ResourceType.AUTHZ_POLICY,
        )
    ),
) -> UserAuthzSummaryResponse:
    """Inspect effective roles, permissions, and grant history for a user account."""
    user_doc = _find_user_doc(db, target_user_id)
    if user_doc is None:
        raise NotFoundError("Target user account was not found")

    uid = str(user_doc["_id"])
    principal = resolver.resolve_principal(uid, user_doc=user_doc, bypass_cache=True)
    roles = effective_roles_for_principal(principal)
    perms = effective_permissions_for_principal(principal)
    grants = MongoRoleGrantRepository(db).list_grants_for_user(uid, include_inactive=True)

    return UserAuthzSummaryResponse(
        user_id=uid,
        email=user_doc.get("email"),
        first_name=user_doc.get("first_name"),
        last_name=user_doc.get("last_name"),
        legacy_role=user_doc.get("role"),
        legacy_admin_role=user_doc.get("admin_role"),
        account_status=str(user_doc.get("status") or "Active"),
        effective_roles=[r.value for r in roles],
        effective_permissions=sorted(p.value for p in perms),
        is_admin=any(ROLE_CATALOG[r].is_admin for r in roles if r in ROLE_CATALOG),
        policy_version=principal.policy_version,
        grants=[_serialize_grant(item) for item in grants],
    )


@admin_authz_router.post("/grants", status_code=201, response_model=RoleGrantMutationResponse)
def create_authz_grant(
    payload: CreateRoleGrantSchema,
    request: Request,
    db: Database = Depends(resolve_authz_db),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    resolver: PrincipalAuthorizationResolver = Depends(get_authorization_resolver),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _recent_user: Mapping[str, Any] = Depends(require_recent_auth()),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AUTHZ_POLICY_GRANT,
            resource_type=ResourceType.AUTHZ_POLICY,
        )
    ),
) -> RoleGrantMutationResponse:
    """Create a scoped, auditable explicit role or permission grant with step-up reauth."""
    target_doc = _find_user_doc(db, payload.user_id)
    if target_doc is None:
        raise NotFoundError("Target user account was not found")

    target_uid = str(target_doc["_id"])
    parsed_role = parse_role_id(payload.role_id) if payload.role_id else None
    parsed_perms = frozenset(parse_permission(p) for p in payload.permissions)
    scope = GrantScope(scope_type=payload.scope_type, scope_id=payload.scope_id)

    grant_repo = MongoRoleGrantRepository(db)
    version_repo = MongoPolicyVersionRepository(db)
    target_principal = resolver.resolve_principal(
        target_uid,
        user_doc=target_doc,
        bypass_cache=True,
    )
    target_roles = effective_roles_for_principal(target_principal)
    active_super_count = _count_active_super_admins(db, grant_repo)

    validate_role_grant_request(
        actor=principal,
        target_user_id=target_uid,
        target_current_roles=target_roles,
        target_role=parsed_role,
        target_permissions=parsed_perms,
        effect=payload.effect,
        active_super_admin_count=active_super_count,
    )

    now = datetime.now(timezone.utc)
    entity = RoleGrantEntity(
        grant_id=str(uuid.uuid4()),
        user_id=target_uid,
        effect=payload.effect,
        role_id=parsed_role,
        permissions=parsed_perms,
        scope=scope,
        granted_by=principal.user_id,
        reason=payload.reason,
        source="admin_grant",
        created_at=now,
        effective_from=payload.effective_from,
        expires_at=payload.expires_at,
    )
    created = grant_repo.create_grant(entity)
    new_version = version_repo.bump_policy_version(
        updated_by=principal.user_id,
        reason=f"grant:{created.grant_id}",
    )
    resolver.invalidate_user(target_uid)

    audit_logger.log_mutation(
        event_type=AuthzAuditEventType.GRANT_CREATED,
        actor_user_id=str(principal.user_id or ""),
        target_user_id=target_uid,
        permission=",".join(sorted(p.value for p in parsed_perms)) or None,
        decision_reason=payload.effect.value,
        scope_type=scope.scope_type.value,
        scope_id=scope.scope_id,
        matched_role=parsed_role.value if parsed_role else None,
        matched_grant_id=created.grant_id,
        policy_version=new_version,
        metadata={
            "reason": payload.reason,
            "method": request.method,
            "path": str(request.url.path),
        },
    )
    return RoleGrantMutationResponse(grant=_serialize_grant(created), policy_version=new_version)


@admin_authz_router.delete("/grants/{grant_id}", response_model=RoleGrantMutationResponse)
def revoke_authz_grant(
    grant_id: str,
    request: Request,
    reason: str = Query("Administrative revocation", min_length=3, max_length=250),
    db: Database = Depends(resolve_authz_db),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    resolver: PrincipalAuthorizationResolver = Depends(get_authorization_resolver),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _recent_user: Mapping[str, Any] = Depends(require_recent_auth()),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AUTHZ_POLICY_REVOKE,
            resource_type=ResourceType.AUTHZ_POLICY,
        )
    ),
) -> RoleGrantMutationResponse:
    """Revoke an existing active role/permission grant atomically with step-up verification."""
    cleaned_id = str(grant_id or "").strip()
    if not cleaned_id:
        raise ValidationError("grant_id must be non-empty")

    grant_repo = MongoRoleGrantRepository(db)
    version_repo = MongoPolicyVersionRepository(db)
    existing = grant_repo.get_grant_by_id(cleaned_id)
    if existing is None:
        raise NotFoundError("Authorization grant was not found")
    if existing.revoked_at is not None:
        raise ConflictError("Authorization grant has already been revoked")

    target_doc = _find_user_doc(db, existing.user_id)
    if target_doc is not None:
        target_principal = resolver.resolve_principal(
            existing.user_id,
            user_doc=target_doc,
            bypass_cache=True,
        )
        target_roles = effective_roles_for_principal(target_principal)
    else:
        target_roles = (existing.role_id,) if existing.role_id is not None else ()

    active_super_count = _count_active_super_admins(db, grant_repo)
    validate_grant_revocation(
        actor=principal,
        grant=existing,
        target_current_roles=target_roles,
        active_super_admin_count=active_super_count,
    )

    now = datetime.now(timezone.utc)
    revoked = grant_repo.revoke_grant(
        cleaned_id,
        revoked_by=str(principal.user_id or ""),
        revoked_at=now,
        reason=reason,
    )
    if revoked is None:
        raise ConflictError("Authorization grant was revoked concurrently")

    new_version = version_repo.bump_policy_version(
        updated_by=principal.user_id,
        reason=f"revoke:{revoked.grant_id}",
    )
    resolver.invalidate_user(existing.user_id)

    audit_logger.log_mutation(
        event_type=AuthzAuditEventType.GRANT_REVOKED,
        actor_user_id=str(principal.user_id or ""),
        target_user_id=existing.user_id,
        matched_role=existing.role_id.value if existing.role_id else None,
        matched_grant_id=revoked.grant_id,
        policy_version=new_version,
        metadata={
            "reason": reason,
            "method": request.method,
            "path": str(request.url.path),
        },
    )
    return RoleGrantMutationResponse(grant=_serialize_grant(revoked), policy_version=new_version)


@admin_authz_router.get("/audit", response_model=AuthzAuditListResponse)
def list_authz_audit_events(
    actor_user_id: Optional[str] = Query(None, max_length=128),
    target_user_id: Optional[str] = Query(None, max_length=128),
    decision_outcome: Optional[str] = Query(None, max_length=32),
    correlation_id: Optional[str] = Query(None, max_length=64),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Database = Depends(resolve_authz_db),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _decision: PolicyDecision = Depends(
        require_any_permission(
            (Permission.AUDIT_LOG_READ, Permission.SECURITY_AUDIT_READ),
            resource_type=ResourceType.AUDIT_LOG,
        )
    ),
) -> AuthzAuditListResponse:
    """List redacted authorization audit logs respecting caller governance scope."""
    audit_repo = MongoAuthzAuditRepository(db)
    perms = effective_permissions_for_principal(principal)
    can_view_governance_mutations = Permission.AUTHZ_POLICY_READ in perms

    effective_outcome = decision_outcome
    if not can_view_governance_mutations and effective_outcome == "mutation":
        return AuthzAuditListResponse(items=[], total=0, limit=limit, offset=offset)

    query = AuthzAuditQuery(
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        decision_outcome=effective_outcome,
        correlation_id=correlation_id,
        limit=limit,
        offset=offset,
    )
    raw_items = audit_repo.query_events(query)
    if not can_view_governance_mutations:
        filtered_items = [
            item
            for item in raw_items
            if item.get("event_type")
            in (AuthzAuditEventType.ACCESS_ALLOWED.value, AuthzAuditEventType.ACCESS_DENIED.value)
        ]
        return AuthzAuditListResponse(
            items=filtered_items,
            total=len(filtered_items),
            limit=limit,
            offset=offset,
        )

    total = audit_repo.count_events(query)
    return AuthzAuditListResponse(
        items=list(raw_items),
        total=total,
        limit=limit,
        offset=offset,
    )
