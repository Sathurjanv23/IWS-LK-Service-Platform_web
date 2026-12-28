"""FastAPI composition-root dependency providers for organization multi-tenancy (FEAT-006)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Callable

from fastapi import Depends, Header, Request
from pymongo.database import Database

from app.bootstrap.authz_providers import _fallback_state_db, get_policy_principal, resolve_authz_db
from app.bootstrap.providers import get_settings
from app.core.settings import EnterpriseSettings
from app.database import db as _default_app_db
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.infrastructure.messaging.org_invite_delivery import SmtpInviteDeliveryAdapter
from app.infrastructure.observability import get_correlation_id
from app.infrastructure.security.tenant_proof import MongoTenantProofProvider
from app.modules.authorization import Permission, PolicyDecision, PolicyPrincipal, RoleId, effective_roles_for_principal
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.application import OrganizationSwitchService
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.invitation_service import InvitationWorkflowService
from app.modules.organizations.invitations import InviteDeliveryPort
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole, OrganizationMemberEntity
from app.modules.organizations.membership_service import MembershipManagementService
from app.modules.organizations.rbac import TENANT_ROLE_PERMISSIONS, evaluate_tenant_access
from app.modules.organizations.scoping import (
    ORGANIZATION_ONLY_VISIBILITY,
    ensure_tenant_isolation_match,
    normalize_task_visibility,
)
from app.modules.organizations.settings_service import OrganizationSettingsService
from app.shared.errors import AuthorizationError
from app.utils.auth import get_current_user

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VerifiedOrgAccess:
    """Resolved verified organization context, active membership, and policy decision."""

    principal: PolicyPrincipal
    organization: OrganizationEntity
    membership: OrganizationMemberEntity
    tenant_context: TenantContext
    decision: PolicyDecision
    correlation_id: str | None


def get_org_db(
    request: Request,
    db: Database[Any] = Depends(resolve_authz_db),
) -> Database[Any]:
    """Resolve active MongoDB handle honoring FastAPI overrides and test fixtures."""
    return _fallback_state_db(db, request)


def get_org_repository(db: Database[Any] = Depends(get_org_db)) -> MongoOrganizationRepository:
    return MongoOrganizationRepository(db)


def get_org_settings_repository(db: Database[Any] = Depends(get_org_db)) -> MongoOrganizationSettingsRepository:
    return MongoOrganizationSettingsRepository(db)


def get_org_membership_repository(db: Database[Any] = Depends(get_org_db)) -> MongoMembershipRepository:
    return MongoMembershipRepository(db)


def get_org_invitation_repository(db: Database[Any] = Depends(get_org_db)) -> MongoInvitationRepository:
    return MongoInvitationRepository(db)


def get_org_audit_repository(db: Database[Any] = Depends(get_org_db)) -> MongoOrgAuditRepository:
    return MongoOrgAuditRepository(db)


def get_org_stats_repository(db: Database[Any] = Depends(get_org_db)) -> MongoScopedResourceStatsRepository:
    return MongoScopedResourceStatsRepository(db)


def get_tenant_proof_provider(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
) -> MongoTenantProofProvider:
    return MongoTenantProofProvider(org_repo=org_repo, membership_repo=membership_repo)


def get_org_switch_service(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
) -> OrganizationSwitchService:
    return OrganizationSwitchService(
        org_repo=org_repo,
        membership_repo=membership_repo,
        audit_repo=audit_repo,
    )


def get_org_lifecycle_service(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
    settings_repo: MongoOrganizationSettingsRepository = Depends(get_org_settings_repository),
    stats_repo: MongoScopedResourceStatsRepository = Depends(get_org_stats_repository),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
    app_settings: EnterpriseSettings = Depends(get_settings),
) -> OrganizationLifecycleService:
    return OrganizationLifecycleService(
        org_repo=org_repo,
        membership_repo=membership_repo,
        settings_repo=settings_repo,
        stats_repo=stats_repo,
        audit_repo=audit_repo,
        default_retention_days=app_settings.organizations.deletion_retention_days,
    )


def get_membership_management_service(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
) -> MembershipManagementService:
    return MembershipManagementService(
        org_repo=org_repo,
        membership_repo=membership_repo,
        audit_repo=audit_repo,
    )


def get_org_invite_delivery_port(
    app_settings: EnterpriseSettings = Depends(get_settings),
) -> InviteDeliveryPort:
    return SmtpInviteDeliveryAdapter(frontend_url=app_settings.cors.frontend_url)


def get_invitation_workflow_service(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
    invite_repo: MongoInvitationRepository = Depends(get_org_invitation_repository),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
    delivery_port: InviteDeliveryPort = Depends(get_org_invite_delivery_port),
    app_settings: EnterpriseSettings = Depends(get_settings),
) -> InvitationWorkflowService:
    invite_pepper = (
        app_settings.organizations.invite_pepper
        or app_settings.auth.otp_pepper
        or app_settings.auth.secret_key
    )
    return InvitationWorkflowService(
        org_repo=org_repo,
        membership_repo=membership_repo,
        invite_repo=invite_repo,
        invite_pepper=invite_pepper,
        audit_repo=audit_repo,
        delivery_port=delivery_port,
        default_ttl_hours=app_settings.organizations.invite_ttl_hours,
        max_resends=app_settings.organizations.invite_max_resends,
        resend_cooldown_seconds=app_settings.organizations.invite_resend_cooldown_seconds,
    )


def get_org_settings_service(
    org_repo: MongoOrganizationRepository = Depends(get_org_repository),
    membership_repo: MongoMembershipRepository = Depends(get_org_membership_repository),
    settings_repo: MongoOrganizationSettingsRepository = Depends(get_org_settings_repository),
    invite_repo: MongoInvitationRepository = Depends(get_org_invitation_repository),
    stats_repo: MongoScopedResourceStatsRepository = Depends(get_org_stats_repository),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
) -> OrganizationSettingsService:
    return OrganizationSettingsService(
        org_repo=org_repo,
        membership_repo=membership_repo,
        settings_repo=settings_repo,
        invite_repo=invite_repo,
        stats_repo=stats_repo,
        audit_repo=audit_repo,
    )


def resolve_optional_tenant_context_for_db(
    *,
    auth_db: Database[Any],
    request: Request,
    user_id: str,
    x_organization_id: str | None,
) -> TenantContext:
    """Resolve verified TenantContext using an explicit Database handle."""
    claimed = (x_organization_id or "").strip()
    if not claimed:
        return TenantContext(organization_id=None, verified_by_server=False, source="personal_mode")

    proof_provider = MongoTenantProofProvider.from_database(auth_db)
    ctx = proof_provider.resolve_tenant_context(user_id=user_id, claimed_organization_id=claimed)
    if not ctx.verified_by_server:
        cid = get_correlation_id()
        try:
            MongoOrgAuditRepository(auth_db).record_safe(
                organization_id=claimed,
                event_type=OrgAuditEventType.TENANT_CONTEXT_DENIED,
                actor_user_id=user_id or "anonymous",
                scope_source="header_claim_rejected",
                correlation_id=None if cid in ("", "-") else cid,
                metadata={"method": request.method, "path": str(request.url.path)},
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed recording tenant context denial audit event: %s", exc)
        raise AuthorizationError("Invalid or unauthorized organization context", code="tenant_unverified")
    return ctx


def get_optional_tenant_context(
    request: Request,
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    current_user: dict[str, Any] = Depends(get_current_user),
    auth_db: Database[Any] = Depends(get_org_db),
) -> TenantContext:
    """
    Resolve request TenantContext strictly from server-side membership.

    - Omitted ``X-Organization-Id`` keeps the caller in Personal Mode (legacy-compatible).
    - Non-empty ``X-Organization-Id`` must resolve an active membership in a non-archived
      organization; spoofed or unauthorized IDs fail closed with HTTP 403.
    """
    user_id = str(current_user.get("_id") or "").strip()
    return resolve_optional_tenant_context_for_db(
        auth_db=auth_db,
        request=request,
        user_id=user_id,
        x_organization_id=x_organization_id,
    )


def require_org_permission(
    permission: Permission,
    *,
    allow_non_active_org: bool = False,
) -> Callable[..., VerifiedOrgAccess]:
    """Build a FastAPI dependency verifying org path membership and tenant RBAC permissions."""

    def _dependency(
        org_id: str,
        request: Request,
        x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
        principal: PolicyPrincipal = Depends(get_policy_principal),
        proof_provider: MongoTenantProofProvider = Depends(get_tenant_proof_provider),
        audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
    ) -> VerifiedOrgAccess:
        cleaned_path_org = (org_id or "").strip()
        cleaned_header_org = (x_organization_id or "").strip()
        if cleaned_header_org and cleaned_header_org != cleaned_path_org:
            raise AuthorizationError(
                "Active organization header does not match target organization",
                code="cross_tenant_denied",
            )

        org, member, tenant_ctx = proof_provider.resolve_verified_workspace(
            user_id=principal.user_id or "",
            claimed_organization_id=cleaned_path_org,
            allow_non_active_org=True,
        )
        decision = evaluate_tenant_access(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=permission,
            allow_non_active_org=allow_non_active_org,
        )
        cid_raw = get_correlation_id()
        cid = None if cid_raw in ("", "-") else cid_raw
        if not decision.allowed:
            try:
                audit_repo.append_event(
                    OrgAuditEvent(
                        event_id=f"oae_{uuid.uuid4().hex}",
                        organization_id=org.organization_id,
                        event_type=OrgAuditEventType.TENANT_CONTEXT_DENIED,
                        actor_user_id=principal.user_id or "anonymous",
                        target_resource_id=org.organization_id,
                        scope_source="org_permission_denied",
                        correlation_id=cid,
                        metadata={
                            "permission": permission.value,
                            "method": request.method,
                            "path": str(request.url.path),
                            "reason": decision.reason.value,
                        },
                    )
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed recording organization permission denial audit event: %s", exc)
            raise AuthorizationError(decision.detail)

        return VerifiedOrgAccess(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            decision=decision,
            correlation_id=cid,
        )

    return _dependency


def authorize_tenant_resource_creation(
    *,
    auth_db: Database[Any],
    principal: PolicyPrincipal,
    tenant_ctx: TenantContext,
    permission: Permission,
    requested_visibility: str | None = None,
) -> tuple[str | None, str]:
    """Verify tenant create permission and resolve server-backed organization_id & visibility."""
    org_id = tenant_ctx.organization_id if tenant_ctx.verified_by_server else None
    if not org_id:
        vis = normalize_task_visibility(requested_visibility, organization_id=None)
        return None, vis

    proof = MongoTenantProofProvider.from_database(auth_db)
    org, member, verified_ctx = proof.resolve_verified_workspace(
        user_id=principal.user_id or "",
        claimed_organization_id=org_id,
        allow_non_active_org=False,
    )
    decision = evaluate_tenant_access(
        principal=principal,
        organization=org,
        membership=member,
        tenant_context=verified_ctx,
        permission=permission,
        allow_non_active_org=False,
    )
    if not decision.allowed:
        raise AuthorizationError(decision.detail, code="cross_tenant_denied")

    settings_doc: OrganizationSettings | None = MongoOrganizationSettingsRepository(auth_db).get_by_org_id(
        org.organization_id
    )
    default_vis = settings_doc.default_task_visibility if settings_doc is not None else None
    vis = normalize_task_visibility(
        requested_visibility,
        org_default_visibility=default_vis,
        organization_id=org.organization_id,
    )
    return org.organization_id, vis


def resolve_collection_org_db(dep_db: Database[Any], collection: Any = None) -> Database[Any]:
    """Resolve active Mongo database honoring both get_db overrides and collection monkeypatches."""
    if dep_db is not _default_app_db:
        return dep_db
    col_db = getattr(collection, "database", None) if collection is not None else None
    if col_db is not None and col_db is not _default_app_db:
        return col_db
    return dep_db


def authorize_scoped_record_access(
    *,
    auth_db: Database[Any],
    principal: PolicyPrincipal,
    tenant_ctx: TenantContext,
    record_org_id: str | None,
    tenant_permission: Permission | None = None,
    allow_non_active_org: bool = True,
    allow_external_marketplace: bool = False,
    visibility: str | None = None,
    assigned_worker_id: str | None = None,
    allow_platform_admin: bool = False,
    check_external_apply_policy: bool = False,
) -> MemberRole | None:
    """Enforce fail-closed multi-tenant isolation across tasks, applications, and private files."""
    rec_org = (record_org_id or "").strip() or None

    if tenant_ctx.verified_by_server:
        ensure_tenant_isolation_match(
            claimed_org_id=tenant_ctx.organization_id,
            verified_by_server=True,
            record_org_id=rec_org,
        )
        if rec_org is None:
            raise AuthorizationError("Cross-tenant resource access denied", code="cross_tenant_denied")
        proof = MongoTenantProofProvider.from_database(auth_db)
        org, member, verified_ctx = proof.resolve_verified_workspace(
            user_id=principal.user_id or "",
            claimed_organization_id=rec_org,
            allow_non_active_org=allow_non_active_org,
        )
        if tenant_permission is not None and (
            tenant_permission in TENANT_ROLE_PERMISSIONS[MemberRole.OWNER]
        ):
            perm_to_check = (
                tenant_permission
                if member.role == MemberRole.OWNER or tenant_permission in TENANT_ROLE_PERMISSIONS[member.role]
                else None
            )
            if tenant_permission in (
                Permission.TASK_CREATE,
                Permission.TASK_READ,
                Permission.TASK_LIST,
                Permission.TASK_UPDATE,
                Permission.FILE_READ,
                Permission.FILE_UPLOAD,
            ):
                decision = evaluate_tenant_access(
                    principal=principal,
                    organization=org,
                    membership=member,
                    tenant_context=verified_ctx,
                    permission=tenant_permission,
                    allow_non_active_org=allow_non_active_org,
                )
                if not decision.allowed:
                    raise AuthorizationError(decision.detail, code="cross_tenant_denied")
            elif perm_to_check is None and member.role == MemberRole.VIEWER:
                raise AuthorizationError(
                    "Organization viewers cannot mutate tenant operational records",
                    code="cross_tenant_denied",
                )
        return member.role

    if rec_org is None:
        return None

    if allow_platform_admin:
        eff_roles = frozenset(effective_roles_for_principal(principal))
        if eff_roles & {RoleId.ADMIN, RoleId.SUPER_ADMIN}:
            return None

    if assigned_worker_id and principal.user_id and assigned_worker_id == principal.user_id and allow_external_marketplace:
        return None

    proof = MongoTenantProofProvider.from_database(auth_db)
    personal_ctx = proof.resolve_tenant_context(user_id=principal.user_id or "", claimed_organization_id=rec_org)
    if personal_ctx.verified_by_server:
        org, member, verified_ctx = proof.resolve_verified_workspace(
            user_id=principal.user_id or "",
            claimed_organization_id=rec_org,
            allow_non_active_org=allow_non_active_org,
        )
        if tenant_permission in (
            Permission.TASK_CREATE,
            Permission.TASK_READ,
            Permission.TASK_LIST,
            Permission.TASK_UPDATE,
            Permission.FILE_READ,
            Permission.FILE_UPLOAD,
        ):
            decision = evaluate_tenant_access(
                principal=principal,
                organization=org,
                membership=member,
                tenant_context=verified_ctx,
                permission=tenant_permission,
                allow_non_active_org=allow_non_active_org,
            )
            if not decision.allowed:
                raise AuthorizationError(decision.detail, code="cross_tenant_denied")
        return member.role

    if allow_external_marketplace and (visibility or "").strip().lower() != ORGANIZATION_ONLY_VISIBILITY:
        org_doc = MongoOrganizationRepository(auth_db).get_by_id(rec_org)
        if org_doc is None or not org_doc.is_active:
            raise AuthorizationError("Target organization workspace is not active", code="cross_tenant_denied")
        if check_external_apply_policy:
            settings_doc = MongoOrganizationSettingsRepository(auth_db).get_by_org_id(rec_org)
            if settings_doc is not None and not settings_doc.allow_external_worker_applications:
                raise AuthorizationError(
                    "External worker applications are disabled by organization settings",
                    code="external_applications_disabled",
                )
        return None

    raise AuthorizationError("Cross-tenant resource access denied", code="cross_tenant_denied")
