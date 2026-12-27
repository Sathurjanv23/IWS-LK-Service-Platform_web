"""Application service for organization settings, entitlement seat summaries, usage metering, audit reads, and export policy."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.audit import (
    OrgAuditEvent,
    OrgAuditEventType,
    OrgAuditQuery,
    OrgAuditRepository,
)
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.entitlements import (
    OrganizationExportSummary,
    OrganizationSettings,
    SeatUsageSummary,
    TenantEntitlement,
    UsageMeterSnapshot,
    WorkspacePlanTier,
    build_usage_meter_snapshot,
    default_entitlement_for_tier,
)
from app.modules.organizations.membership import OrganizationMemberEntity
from app.modules.organizations.rbac import require_tenant_permission
from app.modules.organizations.repositories import (
    InvitationRepository,
    MembershipRepository,
    OrganizationRepository,
    OrganizationSettingsRepository,
    ScopedResourceStatsRepository,
)
from app.shared.errors import AuthorizationError, DomainRuleError, NotFoundError
from app.shared.pagination import PageResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrganizationEntitlementOverview:
    """Combined non-billing entitlement limits, live seat calculation, and usage telemetry."""

    organization: OrganizationEntity
    entitlement: TenantEntitlement
    seats: SeatUsageSummary
    usage: UsageMeterSnapshot


class OrganizationSettingsService:
    """Use cases for workspace settings, read-only entitlement metering, audit logs, and metadata export."""

    def __init__(
        self,
        *,
        org_repo: OrganizationRepository,
        membership_repo: MembershipRepository,
        settings_repo: OrganizationSettingsRepository,
        invite_repo: InvitationRepository,
        stats_repo: ScopedResourceStatsRepository,
        audit_repo: OrgAuditRepository,
    ) -> None:
        self._org_repo = org_repo
        self._membership_repo = membership_repo
        self._settings_repo = settings_repo
        self._invite_repo = invite_repo
        self._stats_repo = stats_repo
        self._audit_repo = audit_repo

    def _safe_audit(self, event: OrgAuditEvent) -> None:
        try:
            self._audit_repo.append_event(event)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed writing settings audit event %s: %s", event.event_type.value, exc)

    def _load_actor_workspace(
        self,
        *,
        organization_id: str,
        actor_user_id: str,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, TenantContext]:
        org = self._org_repo.get_by_id(organization_id)
        if org is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        member = self._membership_repo.get_by_org_and_user(org.organization_id, actor_user_id)
        if member is None or not member.is_active:
            raise AuthorizationError("Active organization membership is required", code="tenant_unverified")
        return org, member, TenantContext.verified(org.organization_id, source="server_membership")

    def _resolve_entitlement(self, organization: OrganizationEntity) -> TenantEntitlement:
        # Read-only tier mapping ahead of commercial subscription tables (no billing side-effects)
        if organization.org_type.value == "enterprise":
            return default_entitlement_for_tier(WorkspacePlanTier.ENTERPRISE)
        return default_entitlement_for_tier(WorkspacePlanTier.FREE_FOUNDATION)

    def get_settings(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        now: datetime | None = None,
    ) -> OrganizationSettings:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_SETTINGS_READ,
            allow_non_active_org=True,
            now=ts,
        )
        existing = self._settings_repo.get_by_org_id(org.organization_id)
        return existing or OrganizationSettings(organization_id=org.organization_id, updated_at=org.updated_at)

    def update_settings(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        default_task_visibility: str | None = None,
        allow_external_worker_applications: bool | None = None,
        require_member_invite_approval: bool | None = None,
        default_locale: str | None = None,
        audit_retention_days: int | None = None,
        data_export_enabled: bool | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationSettings:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_SETTINGS_UPDATE,
            now=ts,
        )
        current = self._settings_repo.get_by_org_id(org.organization_id)
        base = current or OrganizationSettings(organization_id=org.organization_id, updated_at=org.updated_at)
        updated = base.update(
            default_task_visibility=default_task_visibility,
            allow_external_worker_applications=allow_external_worker_applications,
            require_member_invite_approval=require_member_invite_approval,
            default_locale=default_locale,
            audit_retention_days=audit_retention_days,
            data_export_enabled=data_export_enabled,
            now=ts,
        )
        saved = self._settings_repo.upsert(updated, expected_version=current.version if current else None)
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.SETTINGS_UPDATED,
                actor_user_id=principal.user_id or "",
                target_resource_id=org.organization_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={
                    "default_locale": saved.default_locale,
                    "default_task_visibility": saved.default_task_visibility,
                    "data_export_enabled": saved.data_export_enabled,
                },
            )
        )
        return saved

    def get_entitlement_and_usage(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        now: datetime | None = None,
    ) -> OrganizationEntitlementOverview:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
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
        entitlement = self._resolve_entitlement(org)
        active_members = self._membership_repo.count_active_members(org.organization_id)
        pending_invites = self._invite_repo.count_pending_for_org(org.organization_id)
        counts = self._stats_repo.get_org_usage_counts(org.organization_id)
        seats = SeatUsageSummary(
            active_members=active_members,
            pending_invites=pending_invites,
            max_seats=entitlement.max_seats,
        )
        usage = build_usage_meter_snapshot(
            organization_id=org.organization_id,
            captured_at=ts,
            active_seats=active_members,
            pending_invites=pending_invites,
            active_tasks_count=counts.get("active_tasks", 0),
            storage_files_count=counts.get("storage_files", 0),
        )
        return OrganizationEntitlementOverview(
            organization=org,
            entitlement=entitlement,
            seats=seats,
            usage=usage,
        )

    def generate_export_summary(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationExportSummary:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_EXPORT,
            allow_non_active_org=True,
            now=ts,
        )
        settings = self._settings_repo.get_by_org_id(org.organization_id) or OrganizationSettings(
            organization_id=org.organization_id,
            updated_at=org.updated_at,
        )
        entitlement = self._resolve_entitlement(org)
        if not settings.data_export_enabled or not entitlement.data_export_allowed:
            raise DomainRuleError(
                "Organization data export is disabled by workspace settings or entitlement policy",
                code="org_export_disabled",
            )

        active_members = self._membership_repo.count_active_members(org.organization_id)
        pending_invites = self._invite_repo.count_pending_for_org(org.organization_id)
        counts = self._stats_repo.get_org_usage_counts(org.organization_id)
        usage = build_usage_meter_snapshot(
            organization_id=org.organization_id,
            captured_at=ts,
            active_seats=active_members,
            pending_invites=pending_invites,
            active_tasks_count=counts.get("active_tasks", 0),
            storage_files_count=counts.get("storage_files", 0),
        )
        summary = OrganizationExportSummary(
            organization_id=org.organization_id,
            slug=org.slug,
            display_name=org.display_name,
            legal_name=org.legal_name,
            status=org.status.value,
            exported_at=ts,
            requested_by_user_id=principal.user_id or "",
            member_count=active_members,
            pending_invite_count=pending_invites,
            task_count=counts.get("total_tasks", 0),
            file_count=counts.get("storage_files", 0),
            settings=settings,
            usage_snapshot=usage,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.DATA_EXPORT_GENERATED,
                actor_user_id=principal.user_id or "",
                target_resource_id=org.organization_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"task_count": summary.task_count, "member_count": summary.member_count},
            )
        )
        return summary

    def list_audit_logs(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        page: int = 1,
        page_size: int = 20,
        event_type: OrgAuditEventType | str | None = None,
        actor_user_id: str | None = None,
        now: datetime | None = None,
    ) -> PageResult[OrgAuditEvent]:
        ts = now or datetime.now(timezone.utc)
        org, member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_AUDIT_READ,
            allow_non_active_org=True,
            now=ts,
        )
        query = OrgAuditQuery(
            organization_id=org.organization_id,
            page=page,
            page_size=page_size,
            event_type=event_type,  # type: ignore[arg-type]
            actor_user_id=actor_user_id,
        )
        return self._audit_repo.list_events_for_org(query)
