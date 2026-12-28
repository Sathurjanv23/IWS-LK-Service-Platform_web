"""Pydantic request and response contracts for multi-tenant organization CRUD, workspace switch, and settings."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from app.api.standards import PaginationMeta, serialize_utc_datetime
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import (
    OrganizationExportSummary,
    OrganizationSettings,
    SeatUsageSummary,
    TenantEntitlement,
    UsageMeterSnapshot,
    WorkspacePlanTier,
)
from app.modules.organizations.invitations import InvitationStatus, OrganizationInviteEntity
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from pydantic import BaseModel, ConfigDict, Field, model_validator


def _iso_or_none(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return serialize_utc_datetime(dt)


def _iso_required(dt: datetime) -> str:
    return serialize_utc_datetime(dt) or ""


class OrganizationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(..., min_length=2, max_length=120)
    legal_name: str | None = Field(default=None, max_length=180)
    slug: str | None = Field(default=None, max_length=63)
    org_type: OrganizationType = OrganizationType.SMB
    contact_email: str | None = Field(default=None, max_length=254)
    country_code: str = Field(default="LK", min_length=2, max_length=2)
    default_locale: Literal["en", "ta", "si"] = "en"


class OrganizationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    legal_name: str | None = Field(default=None, min_length=2, max_length=180)
    org_type: OrganizationType | None = None
    contact_email: str | None = Field(default=None, max_length=254)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)


class WorkspaceSwitchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str | None = Field(default=None, max_length=64)


class OrganizationSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_task_visibility: Literal["organization_only", "marketplace_public"] | None = None
    allow_external_worker_applications: bool | None = None
    require_member_invite_approval: bool | None = None
    default_locale: Literal["en", "ta", "si"] | None = None
    audit_retention_days: int | None = Field(default=None, ge=30, le=3650)
    data_export_enabled: bool | None = None


class OrganizationResponse(BaseModel):
    organization_id: str
    slug: str
    display_name: str
    legal_name: str
    org_type: OrganizationType
    status: OrganizationStatus
    owner_user_id: str
    created_by_user_id: str
    created_at: str
    updated_at: str
    version: int
    suspended_at: str | None = None
    suspension_reason: str | None = None
    archived_at: str | None = None
    deletion_requested_at: str | None = None
    retention_until: str | None = None
    contact_email: str | None = None
    country_code: str

    @classmethod
    def from_entity(cls, org: OrganizationEntity) -> OrganizationResponse:
        return cls(
            organization_id=org.organization_id,
            slug=org.slug,
            display_name=org.display_name,
            legal_name=org.legal_name,
            org_type=org.org_type,
            status=org.status,
            owner_user_id=org.owner_user_id,
            created_by_user_id=org.created_by_user_id,
            created_at=_iso_required(org.created_at),
            updated_at=_iso_required(org.updated_at),
            version=org.version,
            suspended_at=_iso_or_none(org.suspended_at),
            suspension_reason=org.suspension_reason,
            archived_at=_iso_or_none(org.archived_at),
            deletion_requested_at=_iso_or_none(org.deletion_requested_at),
            retention_until=_iso_or_none(org.retention_until),
            contact_email=org.contact_email,
            country_code=org.country_code,
        )


class OrganizationMemberResponse(BaseModel):
    member_id: str
    organization_id: str
    user_id: str
    role: MemberRole
    status: MemberStatus
    joined_at: str
    updated_at: str
    join_method: JoinMethod
    invited_by_user_id: str | None = None
    removed_at: str | None = None
    version: int

    @classmethod
    def from_entity(cls, member: OrganizationMemberEntity) -> OrganizationMemberResponse:
        return cls(
            member_id=member.member_id,
            organization_id=member.organization_id,
            user_id=member.user_id,
            role=member.role,
            status=member.status,
            joined_at=_iso_required(member.joined_at),
            updated_at=_iso_required(member.updated_at),
            join_method=member.join_method,
            invited_by_user_id=member.invited_by_user_id,
            removed_at=_iso_or_none(member.removed_at),
            version=member.version,
        )


class OrganizationSettingsResponse(BaseModel):
    organization_id: str
    default_task_visibility: str
    allow_external_worker_applications: bool
    require_member_invite_approval: bool
    default_locale: str
    audit_retention_days: int
    data_export_enabled: bool
    updated_at: str
    version: int

    @classmethod
    def from_entity(cls, settings: OrganizationSettings) -> OrganizationSettingsResponse:
        return cls(
            organization_id=settings.organization_id,
            default_task_visibility=settings.default_task_visibility,
            allow_external_worker_applications=settings.allow_external_worker_applications,
            require_member_invite_approval=settings.require_member_invite_approval,
            default_locale=settings.default_locale,
            audit_retention_days=settings.audit_retention_days,
            data_export_enabled=settings.data_export_enabled,
            updated_at=_iso_required(settings.updated_at),
            version=settings.version,
        )


class OrganizationWorkspaceResponse(BaseModel):
    organization: OrganizationResponse
    membership: OrganizationMemberResponse | None = None
    settings: OrganizationSettingsResponse


class OrganizationSummaryItem(BaseModel):
    organization: OrganizationResponse
    membership: OrganizationMemberResponse


class OrganizationListResponse(BaseModel):
    items: list[OrganizationSummaryItem]
    meta: PaginationMeta


class WorkspaceSwitchResponse(BaseModel):
    mode: Literal["personal", "organization"]
    organization: OrganizationResponse | None = None
    membership: OrganizationMemberResponse | None = None
    organization_id: str | None = None
    verified_by_server: bool
    source: str
    effective_permissions: list[str]


class UsageMeterSnapshotResponse(BaseModel):
    organization_id: str
    captured_at: str
    active_seats: int
    pending_invites: int
    active_tasks_count: int
    storage_files_count: int
    billing_triggered: Literal[False] = False

    @classmethod
    def from_snapshot(cls, snapshot: UsageMeterSnapshot) -> UsageMeterSnapshotResponse:
        return cls(
            organization_id=snapshot.organization_id,
            captured_at=_iso_required(snapshot.captured_at),
            active_seats=snapshot.active_seats,
            pending_invites=snapshot.pending_invites,
            active_tasks_count=snapshot.active_tasks_count,
            storage_files_count=snapshot.storage_files_count,
            billing_triggered=snapshot.billing_triggered,
        )


class OrganizationExportSummaryResponse(BaseModel):
    organization_id: str
    slug: str
    display_name: str
    legal_name: str
    status: str
    exported_at: str
    requested_by_user_id: str
    member_count: int
    pending_invite_count: int
    task_count: int
    file_count: int
    settings: OrganizationSettingsResponse
    usage_snapshot: UsageMeterSnapshotResponse
    billing_side_effects: Literal[False] = False

    @classmethod
    def from_summary(cls, summary: OrganizationExportSummary) -> OrganizationExportSummaryResponse:
        return cls(
            organization_id=summary.organization_id,
            slug=summary.slug,
            display_name=summary.display_name,
            legal_name=summary.legal_name,
            status=summary.status,
            exported_at=_iso_required(summary.exported_at),
            requested_by_user_id=summary.requested_by_user_id,
            member_count=summary.member_count,
            pending_invite_count=summary.pending_invite_count,
            task_count=summary.task_count,
            file_count=summary.file_count,
            settings=OrganizationSettingsResponse.from_entity(summary.settings),
            usage_snapshot=UsageMeterSnapshotResponse.from_snapshot(summary.usage_snapshot),
            billing_side_effects=summary.billing_side_effects,
        )


class OrganizationSuspendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=280)


class OrganizationDeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retention_days: int | None = Field(default=None, ge=7, le=365)


class TenantEntitlementResponse(BaseModel):
    plan_tier: WorkspacePlanTier
    max_seats: int
    max_active_tasks: int
    max_pending_invites: int
    data_export_allowed: bool
    custom_rbac_allowed: bool
    billing_side_effects_enabled: Literal[False] = False

    @classmethod
    def from_entity(cls, entitlement: TenantEntitlement) -> TenantEntitlementResponse:
        return cls(
            plan_tier=entitlement.plan_tier,
            max_seats=entitlement.max_seats,
            max_active_tasks=entitlement.max_active_tasks,
            max_pending_invites=entitlement.max_pending_invites,
            data_export_allowed=entitlement.data_export_allowed,
            custom_rbac_allowed=entitlement.custom_rbac_allowed,
            billing_side_effects_enabled=entitlement.billing_side_effects_enabled,
        )


class SeatUsageSummaryResponse(BaseModel):
    active_members: int
    pending_invites: int
    max_seats: int
    occupied_seats: int
    available_seats: int

    @classmethod
    def from_summary(cls, seats: SeatUsageSummary) -> SeatUsageSummaryResponse:
        return cls(
            active_members=seats.active_members,
            pending_invites=seats.pending_invites,
            max_seats=seats.max_seats,
            occupied_seats=seats.occupied_seats,
            available_seats=seats.available_seats,
        )


class OrganizationEntitlementOverviewResponse(BaseModel):
    organization: OrganizationResponse
    entitlement: TenantEntitlementResponse
    seats: SeatUsageSummaryResponse
    usage: UsageMeterSnapshotResponse


class OrganizationAuditEventResponse(BaseModel):
    event_id: str
    organization_id: str
    event_type: OrgAuditEventType
    actor_user_id: str
    occurred_at: str
    target_user_id: str | None = None
    target_resource_id: str | None = None
    scope_source: str
    correlation_id: str | None = None
    support_reason: str | None = None
    metadata: dict[str, Any]

    @classmethod
    def from_event(cls, event: OrgAuditEvent) -> OrganizationAuditEventResponse:
        return cls(
            event_id=event.event_id,
            organization_id=event.organization_id,
            event_type=event.event_type,
            actor_user_id=event.actor_user_id,
            occurred_at=_iso_required(event.occurred_at),
            target_user_id=event.target_user_id,
            target_resource_id=event.target_resource_id,
            scope_source=event.scope_source,
            correlation_id=event.correlation_id,
            support_reason=event.support_reason,
            metadata=dict(event.metadata),
        )


class OrganizationAuditListResponse(BaseModel):
    items: list[OrganizationAuditEventResponse]
    meta: PaginationMeta


class OrganizationMemberListResponse(BaseModel):
    items: list[OrganizationMemberResponse]
    meta: PaginationMeta


class OrganizationMemberRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MemberRole


class OrganizationOwnershipTransferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_member_id: str | None = Field(default=None, max_length=64)
    target_user_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _validate_target(self) -> OrganizationOwnershipTransferRequest:
        if not ((self.target_member_id or "").strip() or (self.target_user_id or "").strip()):
            raise ValueError("Either target_member_id or target_user_id is required")
        return self


class OrganizationOwnershipTransferResponse(BaseModel):
    organization: OrganizationResponse
    previous_owner: OrganizationMemberResponse
    new_owner: OrganizationMemberResponse


class OrganizationInviteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invited_email: str = Field(..., min_length=3, max_length=254)
    role: MemberRole = MemberRole.MEMBER
    ttl_hours: int | None = Field(default=None, ge=1, le=720)


class OrganizationInviteResendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ttl_hours: int | None = Field(default=None, ge=1, le=720)


class OrganizationInviteAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)


class OrganizationInviteRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str | None = Field(default=None, min_length=16, max_length=256)
    organization_id: str | None = Field(default=None, max_length=64)
    invite_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _validate_target(self) -> OrganizationInviteRejectRequest:
        has_token = bool((self.token or "").strip())
        has_ids = bool((self.organization_id or "").strip() and (self.invite_id or "").strip())
        if not (has_token or has_ids):
            raise ValueError("Either token or both organization_id and invite_id are required")
        return self


class OrganizationInviteResponse(BaseModel):
    invite_id: str
    organization_id: str
    invited_email: str
    role: MemberRole
    status: InvitationStatus
    invited_by_user_id: str
    created_at: str
    expires_at: str
    updated_at: str
    last_sent_at: str
    resend_count: int
    max_resends: int
    accepted_at: str | None = None
    accepted_by_user_id: str | None = None
    rejected_at: str | None = None
    revoked_at: str | None = None
    revoked_by_user_id: str | None = None
    version: int

    @classmethod
    def from_entity(cls, invite: OrganizationInviteEntity) -> OrganizationInviteResponse:
        return cls(
            invite_id=invite.invite_id,
            organization_id=invite.organization_id,
            invited_email=invite.invited_email,
            role=invite.role,
            status=invite.status,
            invited_by_user_id=invite.invited_by_user_id,
            created_at=_iso_required(invite.created_at),
            expires_at=_iso_required(invite.expires_at),
            updated_at=_iso_required(invite.updated_at),
            last_sent_at=_iso_required(invite.last_sent_at),
            resend_count=invite.resend_count,
            max_resends=invite.max_resends,
            accepted_at=_iso_or_none(invite.accepted_at),
            accepted_by_user_id=invite.accepted_by_user_id,
            rejected_at=_iso_or_none(invite.rejected_at),
            revoked_at=_iso_or_none(invite.revoked_at),
            revoked_by_user_id=invite.revoked_by_user_id,
            version=invite.version,
        )


class OrganizationInviteIssuedResponse(BaseModel):
    invitation: OrganizationInviteResponse
    delivered: bool


class OrganizationInviteListResponse(BaseModel):
    items: list[OrganizationInviteResponse]
    meta: PaginationMeta


class OrganizationInviteAcceptedResponse(BaseModel):
    invitation: OrganizationInviteResponse
    membership: OrganizationMemberResponse
    organization: OrganizationResponse


class AdminOrganizationItemResponse(BaseModel):
    organization: OrganizationResponse
    member_count: int
    pending_invite_count: int
    active_tasks_count: int
    total_tasks_count: int
    storage_files_count: int


class AdminOrganizationListResponse(BaseModel):
    items: list[AdminOrganizationItemResponse]
    meta: PaginationMeta
    status_counts: dict[str, int]
    lifecycle_metrics: dict[str, int]


class AdminOrganizationDetailResponse(BaseModel):
    organization: OrganizationResponse
    settings: OrganizationSettingsResponse
    member_count: int
    pending_invite_count: int
    active_tasks_count: int
    total_tasks_count: int
    storage_files_count: int
    support_reason: str
    audit_event_count: int
