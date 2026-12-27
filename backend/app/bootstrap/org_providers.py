"""FastAPI composition-root dependency providers for organization multi-tenancy (FEAT-006)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Callable

from fastapi import Depends, Header, Request
from pymongo.database import Database

from app.bootstrap.authz_providers import _fallback_state_db, get_policy_principal, resolve_authz_db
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
from app.infrastructure.observability import get_correlation_id
from app.infrastructure.security.tenant_proof import MongoTenantProofProvider
from app.modules.authorization import Permission, PolicyDecision, PolicyPrincipal
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.application import OrganizationSwitchService
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.membership import OrganizationMemberEntity
from app.modules.organizations.rbac import evaluate_tenant_access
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


def get_optional_tenant_context(
    request: Request,
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    current_user: dict[str, Any] = Depends(get_current_user),
    proof_provider: MongoTenantProofProvider = Depends(get_tenant_proof_provider),
    audit_repo: MongoOrgAuditRepository = Depends(get_org_audit_repository),
) -> TenantContext:
    """
    Resolve request TenantContext strictly from server-side membership.

    - Omitted ``X-Organization-Id`` keeps the caller in Personal Mode (legacy-compatible).
    - Non-empty ``X-Organization-Id`` must resolve an active membership in a non-archived
      organization; spoofed or unauthorized IDs fail closed with HTTP 403.
    """
    claimed = (x_organization_id or "").strip()
    if not claimed:
        return TenantContext(organization_id=None, verified_by_server=False, source="personal_mode")

    user_id = str(current_user.get("_id") or "").strip()
    ctx = proof_provider.resolve_tenant_context(user_id=user_id, claimed_organization_id=claimed)
    if not ctx.verified_by_server:
        cid = get_correlation_id()
        try:
            audit_repo.record_safe(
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
