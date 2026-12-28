"""Multi-tenant organization CRUD, workspace switching, settings, and export API routes."""

from __future__ import annotations

from typing import Any

from app.api.standards import PaginationMeta
from app.bootstrap.authz_providers import get_policy_principal
from app.bootstrap.org_providers import (
    VerifiedOrgAccess,
    get_invitation_workflow_service,
    get_membership_management_service,
    get_org_lifecycle_service,
    get_org_settings_service,
    get_org_switch_service,
    require_org_permission,
)
from app.infrastructure.observability import get_correlation_id
from app.modules.authorization import Permission, PolicyPrincipal
from app.modules.organizations.application import OrganizationSwitchService
from app.modules.organizations.audit import OrgAuditEventType
from app.modules.organizations.domain import OrganizationStatus
from app.modules.organizations.invitation_service import InvitationWorkflowService
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole, MemberStatus
from app.modules.organizations.membership_service import MembershipManagementService
from app.modules.organizations.repositories import OrganizationListQuery
from app.modules.organizations.settings_service import OrganizationSettingsService
from app.schemas.organization_schema import (
    OrganizationAuditEventResponse,
    OrganizationAuditListResponse,
    OrganizationCreateRequest,
    OrganizationDeletionRequest,
    OrganizationEntitlementOverviewResponse,
    OrganizationExportSummaryResponse,
    OrganizationInviteAcceptedResponse,
    OrganizationInviteAcceptRequest,
    OrganizationInviteCreateRequest,
    OrganizationInviteIssuedResponse,
    OrganizationInviteListResponse,
    OrganizationInviteRejectRequest,
    OrganizationInviteResendRequest,
    OrganizationInviteResponse,
    OrganizationListResponse,
    OrganizationMemberListResponse,
    OrganizationMemberResponse,
    OrganizationMemberRoleUpdateRequest,
    OrganizationOwnershipTransferRequest,
    OrganizationOwnershipTransferResponse,
    OrganizationResponse,
    OrganizationSettingsResponse,
    OrganizationSettingsUpdateRequest,
    OrganizationSummaryItem,
    OrganizationSuspendRequest,
    OrganizationUpdateRequest,
    OrganizationWorkspaceResponse,
    SeatUsageSummaryResponse,
    TenantEntitlementResponse,
    UsageMeterSnapshotResponse,
    WorkspaceSwitchRequest,
    WorkspaceSwitchResponse,
)
from app.utils.auth import get_current_user
from fastapi import APIRouter, Body, Depends, Query, status

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def _correlation_id() -> str | None:
    raw = get_correlation_id()
    return None if raw in ("", "-") else raw


def _display_name(current_user: dict[str, Any]) -> str:
    full = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()
    return full or str(current_user.get("email") or "Workspace Admin")


@router.post("", response_model=OrganizationWorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreateRequest,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationWorkspaceResponse:
    """Create a new multi-tenant organization workspace and establish creator as Owner."""
    view = lifecycle_service.create_organization(
        principal=principal,
        display_name=payload.display_name,
        legal_name=payload.legal_name,
        slug=payload.slug,
        org_type=payload.org_type,
        contact_email=payload.contact_email,
        country_code=payload.country_code,
        default_locale=payload.default_locale,
        correlation_id=_correlation_id(),
    )
    return OrganizationWorkspaceResponse(
        organization=OrganizationResponse.from_entity(view.organization),
        membership=OrganizationMemberResponse.from_entity(view.membership) if view.membership else None,
        settings=OrganizationSettingsResponse.from_entity(view.settings),
    )


@router.get("", response_model=OrganizationListResponse)
def list_my_organizations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    org_status: OrganizationStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=80),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationListResponse:
    """List bounded organizations where the authenticated caller holds active membership."""
    result = lifecycle_service.list_my_organizations(
        principal=principal,
        query=OrganizationListQuery(
            page=page,
            page_size=page_size,
            status=org_status,
            search=search,
        ),
    )
    return OrganizationListResponse(
        items=[
            OrganizationSummaryItem(
                organization=OrganizationResponse.from_entity(org),
                membership=OrganizationMemberResponse.from_entity(member),
            )
            for org, member in result.items
        ],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.post("/switch", response_model=WorkspaceSwitchResponse)
def switch_active_workspace(
    payload: WorkspaceSwitchRequest,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    switch_service: OrganizationSwitchService = Depends(get_org_switch_service),
) -> WorkspaceSwitchResponse:
    """Server-verified workspace selector switching between personal mode and an organization."""
    result = switch_service.switch_workspace(
        actor_user_id=principal.user_id or "",
        organization_id=payload.organization_id,
        correlation_id=_correlation_id(),
    )
    return WorkspaceSwitchResponse(
        mode=result.mode,
        organization=OrganizationResponse.from_entity(result.organization) if result.organization else None,
        membership=OrganizationMemberResponse.from_entity(result.membership) if result.membership else None,
        organization_id=result.tenant_context.organization_id,
        verified_by_server=result.tenant_context.verified_by_server,
        source=result.tenant_context.source,
        effective_permissions=list(result.effective_permissions),
    )


@router.get("/invitations/mine", response_model=OrganizationInviteListResponse)
def list_my_pending_invitations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    _principal: PolicyPrincipal = Depends(get_policy_principal),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteListResponse:
    """List pending organization invitations addressed to the caller's verified account email."""
    result = invitation_service.list_my_pending_invitations(
        actor_email=str(current_user.get("email") or ""),
        page=page,
        page_size=page_size,
    )
    return OrganizationInviteListResponse(
        items=[OrganizationInviteResponse.from_entity(inv) for inv in result.items],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.post("/invitations/accept", response_model=OrganizationInviteAcceptedResponse)
def accept_organization_invitation(
    payload: OrganizationInviteAcceptRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteAcceptedResponse:
    """Accept an organization invitation via hashed secret token in JSON request body."""
    accepted = invitation_service.accept_invitation(
        actor_user_id=principal.user_id or "",
        actor_email=str(current_user.get("email") or ""),
        raw_token=payload.token,
        correlation_id=_correlation_id(),
    )
    return OrganizationInviteAcceptedResponse(
        invitation=OrganizationInviteResponse.from_entity(accepted.invitation),
        membership=OrganizationMemberResponse.from_entity(accepted.membership),
        organization=OrganizationResponse.from_entity(accepted.organization),
    )


@router.post("/invitations/reject", response_model=OrganizationInviteResponse)
def reject_organization_invitation(
    payload: OrganizationInviteRejectRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteResponse:
    """Reject a pending organization invitation by JSON token or invitation identifier."""
    rejected = invitation_service.reject_invitation(
        actor_user_id=principal.user_id or "",
        actor_email=str(current_user.get("email") or ""),
        raw_token=payload.token,
        organization_id=payload.organization_id,
        invite_id=payload.invite_id,
        correlation_id=_correlation_id(),
    )
    return OrganizationInviteResponse.from_entity(rejected)


@router.get("/{org_id}", response_model=OrganizationWorkspaceResponse)
def get_organization_workspace(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_READ, allow_non_active_org=True)
    ),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationWorkspaceResponse:
    """Retrieve organization profile, active caller membership, and workspace settings."""
    view = lifecycle_service.get_organization_workspace(
        principal=access.principal,
        organization_id=access.organization.organization_id,
    )
    return OrganizationWorkspaceResponse(
        organization=OrganizationResponse.from_entity(view.organization),
        membership=OrganizationMemberResponse.from_entity(view.membership) if view.membership else None,
        settings=OrganizationSettingsResponse.from_entity(view.settings),
    )


@router.patch("/{org_id}", response_model=OrganizationResponse)
def update_organization_profile(
    payload: OrganizationUpdateRequest,
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_UPDATE)),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationResponse:
    """Update organization profile details under active tenant ownership/admin policy."""
    updated = lifecycle_service.update_organization_profile(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        display_name=payload.display_name,
        legal_name=payload.legal_name,
        org_type=payload.org_type,
        contact_email=payload.contact_email,
        country_code=payload.country_code,
        correlation_id=access.correlation_id,
    )
    return OrganizationResponse.from_entity(updated)


@router.get("/{org_id}/settings", response_model=OrganizationSettingsResponse)
def get_organization_settings(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_SETTINGS_READ, allow_non_active_org=True)
    ),
    settings_service: OrganizationSettingsService = Depends(get_org_settings_service),
) -> OrganizationSettingsResponse:
    """Read tenant workspace configuration and localization settings."""
    settings = settings_service.get_settings(
        principal=access.principal,
        organization_id=access.organization.organization_id,
    )
    return OrganizationSettingsResponse.from_entity(settings)


@router.put("/{org_id}/settings", response_model=OrganizationSettingsResponse)
def update_organization_settings(
    payload: OrganizationSettingsUpdateRequest,
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_SETTINGS_UPDATE)),
    settings_service: OrganizationSettingsService = Depends(get_org_settings_service),
) -> OrganizationSettingsResponse:
    """Update tenant workspace settings with explicit policy validation and audit trail."""
    saved = settings_service.update_settings(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        default_task_visibility=payload.default_task_visibility,
        allow_external_worker_applications=payload.allow_external_worker_applications,
        require_member_invite_approval=payload.require_member_invite_approval,
        default_locale=payload.default_locale,
        audit_retention_days=payload.audit_retention_days,
        data_export_enabled=payload.data_export_enabled,
        correlation_id=access.correlation_id,
    )
    return OrganizationSettingsResponse.from_entity(saved)


@router.post("/{org_id}/export-summary", response_model=OrganizationExportSummaryResponse)
def export_organization_summary(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_EXPORT, allow_non_active_org=True)
    ),
    settings_service: OrganizationSettingsService = Depends(get_org_settings_service),
) -> OrganizationExportSummaryResponse:
    """Generate a non-billing tenant metadata export summary."""
    summary = settings_service.generate_export_summary(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationExportSummaryResponse.from_summary(summary)


@router.post("/{org_id}/suspend", response_model=OrganizationResponse)
def suspend_organization(
    payload: OrganizationSuspendRequest,
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_SUSPEND, allow_non_active_org=True)
    ),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationResponse:
    """Suspend an active organization workspace after owner authorization."""
    updated = lifecycle_service.suspend_organization(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        reason=payload.reason,
        allow_platform_admin=False,
        correlation_id=access.correlation_id,
    )
    return OrganizationResponse.from_entity(updated)


@router.post("/{org_id}/reactivate", response_model=OrganizationResponse)
def reactivate_organization(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_ACTIVATE, allow_non_active_org=True)
    ),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationResponse:
    """Reactivate a suspended or deletion-pending organization workspace."""
    updated = lifecycle_service.reactivate_organization(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        allow_platform_admin=False,
        correlation_id=access.correlation_id,
    )
    return OrganizationResponse.from_entity(updated)


@router.post("/{org_id}/archive", response_model=OrganizationResponse)
def archive_organization(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_ARCHIVE, allow_non_active_org=True)
    ),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationResponse:
    """Archive an organization when no active workflows block closure."""
    updated = lifecycle_service.archive_organization(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationResponse.from_entity(updated)


@router.post("/{org_id}/deletion-request", response_model=OrganizationResponse)
def request_organization_deletion(
    payload: OrganizationDeletionRequest | None = Body(default=None),
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_DELETE, allow_non_active_org=True)
    ),
    lifecycle_service: OrganizationLifecycleService = Depends(get_org_lifecycle_service),
) -> OrganizationResponse:
    """Place an eligible organization into deletion_pending with safe retention."""
    updated = lifecycle_service.request_deletion(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        retention_days=payload.retention_days if payload is not None else None,
        correlation_id=access.correlation_id,
    )
    return OrganizationResponse.from_entity(updated)


@router.get("/{org_id}/entitlements", response_model=OrganizationEntitlementOverviewResponse)
def get_organization_entitlements(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_READ, allow_non_active_org=True)
    ),
    settings_service: OrganizationSettingsService = Depends(get_org_settings_service),
) -> OrganizationEntitlementOverviewResponse:
    """Inspect non-billing tier entitlements, seat capacity, and usage telemetry."""
    overview = settings_service.get_entitlement_and_usage(
        principal=access.principal,
        organization_id=access.organization.organization_id,
    )
    return OrganizationEntitlementOverviewResponse(
        organization=OrganizationResponse.from_entity(overview.organization),
        entitlement=TenantEntitlementResponse.from_entity(overview.entitlement),
        seats=SeatUsageSummaryResponse.from_summary(overview.seats),
        usage=UsageMeterSnapshotResponse.from_snapshot(overview.usage),
    )


@router.get("/{org_id}/audit-logs", response_model=OrganizationAuditListResponse)
def list_organization_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    event_type: OrgAuditEventType | None = Query(default=None),
    actor_user_id: str | None = Query(default=None, max_length=64),
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_AUDIT_READ, allow_non_active_org=True)
    ),
    settings_service: OrganizationSettingsService = Depends(get_org_settings_service),
) -> OrganizationAuditListResponse:
    """List redacted tenant-isolated organization audit trail events."""
    result = settings_service.list_audit_logs(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        page=page,
        page_size=page_size,
        event_type=event_type,
        actor_user_id=actor_user_id,
    )
    return OrganizationAuditListResponse(
        items=[OrganizationAuditEventResponse.from_event(event) for event in result.items],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.get("/{org_id}/members", response_model=OrganizationMemberListResponse)
def list_organization_members(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    member_status: MemberStatus | None = Query(default=MemberStatus.ACTIVE, alias="status"),
    member_role: MemberRole | None = Query(default=None, alias="role"),
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_MEMBER_LIST, allow_non_active_org=True)
    ),
    membership_service: MembershipManagementService = Depends(get_membership_management_service),
) -> OrganizationMemberListResponse:
    """List bounded organization memberships with optional status and role filters."""
    result = membership_service.list_members(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        page=page,
        page_size=page_size,
        status=member_status,
        role=member_role,
    )
    return OrganizationMemberListResponse(
        items=[OrganizationMemberResponse.from_entity(member) for member in result.items],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.patch("/{org_id}/members/{member_id}/role", response_model=OrganizationMemberResponse)
def update_organization_member_role(
    member_id: str,
    payload: OrganizationMemberRoleUpdateRequest,
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_MEMBER_UPDATE)),
    membership_service: MembershipManagementService = Depends(get_membership_management_service),
) -> OrganizationMemberResponse:
    """Update a member's tenant role while preserving hierarchy and last-owner invariants."""
    saved = membership_service.change_member_role(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        member_id=member_id,
        new_role=payload.role,
        correlation_id=access.correlation_id,
    )
    return OrganizationMemberResponse.from_entity(saved)


@router.post("/{org_id}/transfer-ownership", response_model=OrganizationOwnershipTransferResponse)
def transfer_organization_ownership(
    payload: OrganizationOwnershipTransferRequest,
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_MEMBER_TRANSFER)),
    membership_service: MembershipManagementService = Depends(get_membership_management_service),
) -> OrganizationOwnershipTransferResponse:
    """Atomically transfer organization ownership to an active existing member."""
    org, prev_owner, new_owner = membership_service.transfer_ownership(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        target_member_id=payload.target_member_id,
        target_user_id=payload.target_user_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationOwnershipTransferResponse(
        organization=OrganizationResponse.from_entity(org),
        previous_owner=OrganizationMemberResponse.from_entity(prev_owner),
        new_owner=OrganizationMemberResponse.from_entity(new_owner),
    )


@router.delete("/{org_id}/members/{member_id}", response_model=OrganizationMemberResponse)
def remove_organization_member(
    member_id: str,
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_MEMBER_DELETE)),
    membership_service: MembershipManagementService = Depends(get_membership_management_service),
) -> OrganizationMemberResponse:
    """Remove an existing member from the organization workspace."""
    removed = membership_service.remove_member(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        member_id=member_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationMemberResponse.from_entity(removed)


@router.post("/{org_id}/leave", response_model=OrganizationMemberResponse)
def leave_organization(
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_READ, allow_non_active_org=True)
    ),
    membership_service: MembershipManagementService = Depends(get_membership_management_service),
) -> OrganizationMemberResponse:
    """Allow an active non-sole-owner member to leave the organization voluntarily."""
    left = membership_service.leave_organization(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationMemberResponse.from_entity(left)


@router.post(
    "/{org_id}/invitations",
    response_model=OrganizationInviteIssuedResponse,
    status_code=status.HTTP_201_CREATED,
)
def issue_organization_invitation(
    payload: OrganizationInviteCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_INVITE_CREATE)),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteIssuedResponse:
    """Issue a hashed organization invitation without returning raw secret tokens in the API response."""
    issued = invitation_service.issue_invitation(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        invited_email=payload.invited_email,
        role=payload.role,
        invited_by_name=_display_name(current_user),
        ttl_hours=payload.ttl_hours,
        correlation_id=access.correlation_id,
    )
    return OrganizationInviteIssuedResponse(
        invitation=OrganizationInviteResponse.from_entity(issued.invitation),
        delivered=issued.delivered,
    )


@router.get("/{org_id}/invitations", response_model=OrganizationInviteListResponse)
def list_organization_invitations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_INVITE_LIST, allow_non_active_org=True)
    ),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteListResponse:
    """List pending organization invitations without exposing token hashes."""
    result = invitation_service.list_org_invitations(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        page=page,
        page_size=page_size,
    )
    return OrganizationInviteListResponse(
        items=[OrganizationInviteResponse.from_entity(inv) for inv in result.items],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.post("/{org_id}/invitations/{invite_id}/resend", response_model=OrganizationInviteIssuedResponse)
def resend_organization_invitation(
    invite_id: str,
    payload: OrganizationInviteResendRequest | None = Body(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_INVITE_CREATE)),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteIssuedResponse:
    """Rotate token digest and resend an active invitation within cooldown and cap limits."""
    issued = invitation_service.resend_invitation(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        invite_id=invite_id,
        invited_by_name=_display_name(current_user),
        ttl_hours=payload.ttl_hours if payload is not None else None,
        correlation_id=access.correlation_id,
    )
    return OrganizationInviteIssuedResponse(
        invitation=OrganizationInviteResponse.from_entity(issued.invitation),
        delivered=issued.delivered,
    )


@router.post("/{org_id}/invitations/{invite_id}/revoke", response_model=OrganizationInviteResponse)
def revoke_organization_invitation(
    invite_id: str,
    access: VerifiedOrgAccess = Depends(
        require_org_permission(Permission.ORGANIZATION_INVITE_REVOKE, allow_non_active_org=True)
    ),
    invitation_service: InvitationWorkflowService = Depends(get_invitation_workflow_service),
) -> OrganizationInviteResponse:
    """Revoke a pending organization invitation."""
    revoked = invitation_service.revoke_invitation(
        principal=access.principal,
        organization_id=access.organization.organization_id,
        invite_id=invite_id,
        correlation_id=access.correlation_id,
    )
    return OrganizationInviteResponse.from_entity(revoked)
