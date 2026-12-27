"""Application service for organization creation, profile updates, suspension, archiving, and safe deletion."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import AuthorizationPolicyEngine, PolicyContext, PolicyPrincipal
from app.modules.authorization.scope import GrantScope, ScopeType, TenantContext
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType, OrgAuditRepository
from app.modules.organizations.domain import (
    OrganizationEntity,
    OrganizationStatus,
    OrganizationType,
    derive_org_slug,
    parse_organization_type,
)
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import (
    JoinMethod,
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
)
from app.modules.organizations.rbac import require_tenant_permission
from app.modules.organizations.repositories import (
    MembershipRepository,
    OrganizationListQuery,
    OrganizationRepository,
    OrganizationSettingsRepository,
    ScopedResourceStatsRepository,
)
from app.shared.errors import AuthorizationError, ConflictError, NotFoundError
from app.shared.pagination import PageResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrganizationWorkspaceView:
    """Combined organization aggregate, caller membership, and settings snapshot."""

    organization: OrganizationEntity
    membership: OrganizationMemberEntity | None
    settings: OrganizationSettings


class OrganizationLifecycleService:
    """Use cases managing multi-tenant organization creation and lifecycle transitions."""

    def __init__(
        self,
        *,
        org_repo: OrganizationRepository,
        membership_repo: MembershipRepository,
        settings_repo: OrganizationSettingsRepository,
        stats_repo: ScopedResourceStatsRepository,
        audit_repo: OrgAuditRepository | None = None,
        policy_engine: AuthorizationPolicyEngine | None = None,
        default_retention_days: int = 30,
    ) -> None:
        self._org_repo = org_repo
        self._membership_repo = membership_repo
        self._settings_repo = settings_repo
        self._stats_repo = stats_repo
        self._audit_repo = audit_repo
        self._policy_engine = policy_engine or AuthorizationPolicyEngine()
        self._default_retention_days = default_retention_days

    def _safe_audit(self, event: OrgAuditEvent) -> None:
        if self._audit_repo is None:
            return
        try:
            self._audit_repo.append_event(event)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed writing organization lifecycle audit event %s: %s", event.event_type.value, exc)

    def _authorize_platform_action(
        self,
        *,
        principal: PolicyPrincipal,
        permission: Permission,
        now: datetime,
    ) -> None:
        decision = self._policy_engine.evaluate(
            principal,
            PolicyContext(
                permission=permission,
                scope=GrantScope(ScopeType.PLATFORM, "*"),
                now=now,
            ),
        )
        if not decision.allowed:
            raise AuthorizationError(decision.detail)

    def _require_org_and_member(
        self,
        *,
        organization_id: str,
        user_id: str,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, TenantContext]:
        org = self._org_repo.get_by_id(organization_id)
        if org is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        member = self._membership_repo.get_by_org_and_user(org.organization_id, user_id)
        if member is None or not member.is_active:
            raise AuthorizationError("Active organization membership is required", code="tenant_unverified")
        return org, member, TenantContext.verified(org.organization_id, source="server_membership")

    def create_organization(
        self,
        *,
        principal: PolicyPrincipal,
        display_name: str,
        legal_name: str | None = None,
        slug: str | None = None,
        org_type: OrganizationType | str = OrganizationType.SMB,
        contact_email: str | None = None,
        country_code: str = "LK",
        default_locale: str = "en",
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationWorkspaceView:
        ts = now or datetime.now(timezone.utc)
        self._authorize_platform_action(
            principal=principal,
            permission=Permission.ORGANIZATION_CREATE,
            now=ts,
        )
        actor_id = (principal.user_id or "").strip()
        resolved_slug = derive_org_slug(display_name, explicit_slug=slug)
        resolved_type = parse_organization_type(org_type)
        org_id = f"org_{uuid.uuid4().hex[:16]}"
        member_id = f"mem_{uuid.uuid4().hex[:16]}"

        org = OrganizationEntity(
            organization_id=org_id,
            slug=resolved_slug,
            display_name=display_name,
            legal_name=legal_name or display_name,
            org_type=resolved_type,
            status=OrganizationStatus.ACTIVE,
            owner_user_id=actor_id,
            created_by_user_id=actor_id,
            created_at=ts,
            updated_at=ts,
            contact_email=contact_email.strip().lower() if contact_email and contact_email.strip() else None,
            country_code=country_code,
        )
        owner_member = OrganizationMemberEntity(
            member_id=member_id,
            organization_id=org_id,
            user_id=actor_id,
            role=MemberRole.OWNER,
            status=MemberStatus.ACTIVE,
            joined_at=ts,
            updated_at=ts,
            join_method=JoinMethod.CREATOR,
        )
        settings = OrganizationSettings(
            organization_id=org_id,
            updated_at=ts,
            default_locale=default_locale,
        )
        created_org = self._org_repo.create_with_owner_membership(
            organization=org,
            owner_membership=owner_member,
            settings=settings,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=created_org.organization_id,
                event_type=OrgAuditEventType.TENANT_CREATED,
                actor_user_id=actor_id,
                target_user_id=actor_id,
                target_resource_id=created_org.organization_id,
                scope_source="verified_creator",
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"slug": created_org.slug, "org_type": created_org.org_type.value},
            )
        )
        return OrganizationWorkspaceView(
            organization=created_org,
            membership=owner_member,
            settings=settings,
        )

    def list_my_organizations(
        self,
        *,
        principal: PolicyPrincipal,
        query: OrganizationListQuery | None = None,
        now: datetime | None = None,
    ) -> PageResult[tuple[OrganizationEntity, OrganizationMemberEntity]]:
        ts = now or datetime.now(timezone.utc)
        self._authorize_platform_action(
            principal=principal,
            permission=Permission.ORGANIZATION_LIST,
            now=ts,
        )
        return self._org_repo.list_orgs_for_user(
            principal.user_id or "",
            query or OrganizationListQuery(),
        )

    def get_organization_workspace(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        now: datetime | None = None,
    ) -> OrganizationWorkspaceView:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._require_org_and_member(
            organization_id=organization_id,
            user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_READ,
            allow_non_active_org=True,
            now=ts,
        )
        settings = self._settings_repo.get_by_org_id(org.organization_id) or OrganizationSettings(
            organization_id=org.organization_id,
            updated_at=org.updated_at,
        )
        return OrganizationWorkspaceView(organization=org, membership=member, settings=settings)

    def update_organization_profile(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        display_name: str | None = None,
        legal_name: str | None = None,
        org_type: OrganizationType | str | None = None,
        contact_email: str | None = None,
        country_code: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationEntity:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._require_org_and_member(
            organization_id=organization_id,
            user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_UPDATE,
            now=ts,
        )
        updated = org.update_profile(
            display_name=display_name,
            legal_name=legal_name,
            org_type=org_type,
            contact_email=contact_email,
            country_code=country_code,
            now=ts,
        )
        saved = self._org_repo.update(updated, expected_version=org.version)
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.ORGANIZATION_UPDATED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.organization_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"org_type": saved.org_type.value},
            )
        )
        return saved

    def _authorize_lifecycle_actor(
        self,
        *,
        principal: PolicyPrincipal,
        organization: OrganizationEntity,
        permission: Permission,
        allow_platform_admin: bool,
        now: datetime,
    ) -> tuple[OrganizationMemberEntity | None, str]:
        member = self._membership_repo.get_by_org_and_user(
            organization.organization_id,
            principal.user_id or "",
        )
        if member is not None and member.is_active:
            tenant_ctx = TenantContext.verified(organization.organization_id, source="server_membership")
            require_tenant_permission(
                principal=principal,
                organization=organization,
                membership=member,
                tenant_context=tenant_ctx,
                permission=permission,
                allow_non_active_org=True,
                now=now,
            )
            return member, "verified_membership"

        if allow_platform_admin:
            self._authorize_platform_action(principal=principal, permission=permission, now=now)
            return None, "platform_admin_oversight"

        raise AuthorizationError("Active organization owner privileges required", code="tenant_unverified")

    def suspend_organization(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        reason: str,
        allow_platform_admin: bool = False,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationEntity:
        ts = now or datetime.now(timezone.utc)
        org = self._org_repo.get_by_id(organization_id)
        if org is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        _, scope_source = self._authorize_lifecycle_actor(
            principal=principal,
            organization=org,
            permission=Permission.ORGANIZATION_SUSPEND,
            allow_platform_admin=allow_platform_admin,
            now=ts,
        )
        suspended = org.suspend(reason=reason, now=ts)
        saved = self._org_repo.update(suspended, expected_version=org.version)
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.ORGANIZATION_SUSPENDED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.organization_id,
                scope_source=scope_source,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"status": saved.status.value},
            )
        )
        return saved

    def reactivate_organization(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        allow_platform_admin: bool = False,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationEntity:
        ts = now or datetime.now(timezone.utc)
        org = self._org_repo.get_by_id(organization_id)
        if org is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        _, scope_source = self._authorize_lifecycle_actor(
            principal=principal,
            organization=org,
            permission=Permission.ORGANIZATION_ACTIVATE,
            allow_platform_admin=allow_platform_admin,
            now=ts,
        )
        reactivated = org.reactivate(now=ts)
        saved = self._org_repo.update(reactivated, expected_version=org.version)
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.ORGANIZATION_REACTIVATED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.organization_id,
                scope_source=scope_source,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"status": saved.status.value},
            )
        )
        return saved

    def archive_organization(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationEntity:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._require_org_and_member(
            organization_id=organization_id,
            user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_ARCHIVE,
            allow_non_active_org=True,
            now=ts,
        )
        active_workflows = self._stats_repo.count_active_workflows_for_org(org.organization_id)
        archived = org.archive(now=ts, active_workflow_count=active_workflows)
        try:
            saved = self._org_repo.update(archived, expected_version=org.version)
        except ConflictError:
            raise
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.ORGANIZATION_ARCHIVED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.organization_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"status": saved.status.value},
            )
        )
        return saved

    def request_deletion(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        retention_days: int | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationEntity:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._require_org_and_member(
            organization_id=organization_id,
            user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_DELETE,
            allow_non_active_org=True,
            now=ts,
        )
        active_workflows = self._stats_repo.count_active_workflows_for_org(org.organization_id)
        days = retention_days if retention_days is not None else self._default_retention_days
        pending_delete = org.request_deletion(
            now=ts,
            active_workflow_count=active_workflows,
            retention_days=days,
        )
        saved = self._org_repo.update(pending_delete, expected_version=org.version)
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.DELETION_REQUESTED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.organization_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={
                    "status": saved.status.value,
                    "retention_days": days,
                    "retention_until": saved.retention_until,
                },
            )
        )
        return saved
