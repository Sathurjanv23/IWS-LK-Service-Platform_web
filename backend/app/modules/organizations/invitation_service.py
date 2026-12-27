"""Application service managing hashed organization invitations, resend caps, and multi-tenant acceptance."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType, OrgAuditRepository
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.entitlements import SeatUsageSummary, TenantEntitlement
from app.modules.organizations.invitations import (
    DEFAULT_INVITE_TTL_HOURS,
    DEFAULT_MAX_RESENDS,
    DEFAULT_RESEND_COOLDOWN_SECONDS,
    InvitationStatus,
    InviteDeliveryPort,
    OrganizationInviteEntity,
    generate_invite_token,
    hash_invite_token,
    normalize_invite_email,
)
from app.modules.organizations.membership import (
    JoinMethod,
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
    parse_member_role,
)
from app.modules.organizations.rbac import require_tenant_permission
from app.modules.organizations.repositories import (
    InvitationRepository,
    MembershipRepository,
    OrganizationRepository,
)
from app.shared.errors import (
    AuthorizationError,
    ConflictError,
    DomainRuleError,
    DuplicateResourceError,
    NotFoundError,
    ValidationError,
)
from app.shared.pagination import PageResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IssuedInvitationResult:
    """Returned at issuance/resend time so delivery adapters or tests receive the raw secret without DB storage."""

    invitation: OrganizationInviteEntity
    raw_token: str
    delivered: bool


@dataclass(frozen=True)
class AcceptedInvitationResult:
    """Returned when a recipient atomically accepts an organization invitation."""

    invitation: OrganizationInviteEntity
    membership: OrganizationMemberEntity
    organization: OrganizationEntity


class InvitationWorkflowService:
    """Use cases for issuing, resending, revoking, accepting, and rejecting tenant invitations."""

    def __init__(
        self,
        *,
        org_repo: OrganizationRepository,
        membership_repo: MembershipRepository,
        invite_repo: InvitationRepository,
        invite_pepper: str,
        audit_repo: OrgAuditRepository | None = None,
        delivery_port: InviteDeliveryPort | None = None,
        entitlement: TenantEntitlement | None = None,
        default_ttl_hours: int = DEFAULT_INVITE_TTL_HOURS,
        max_resends: int = DEFAULT_MAX_RESENDS,
        resend_cooldown_seconds: int = DEFAULT_RESEND_COOLDOWN_SECONDS,
    ) -> None:
        cleaned_pepper = (invite_pepper or "").strip()
        if len(cleaned_pepper) < 16:
            raise ValidationError("Valid invitation HMAC pepper is required")
        self._org_repo = org_repo
        self._membership_repo = membership_repo
        self._invite_repo = invite_repo
        self._invite_pepper = cleaned_pepper
        self._audit_repo = audit_repo
        self._delivery_port = delivery_port
        self._entitlement = entitlement or TenantEntitlement()
        self._default_ttl_hours = default_ttl_hours
        self._max_resends = max_resends
        self._resend_cooldown_seconds = resend_cooldown_seconds

    def _safe_audit(self, event: OrgAuditEvent) -> None:
        if self._audit_repo is None:
            return
        try:
            self._audit_repo.append_event(event)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed writing invitation audit event %s: %s", event.event_type.value, exc)

    def _load_actor_workspace(
        self,
        *,
        organization_id: str,
        actor_user_id: str,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, TenantContext]:
        org = self._org_repo.get_by_id(organization_id)
        if org is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        actor_member = self._membership_repo.get_by_org_and_user(org.organization_id, actor_user_id)
        if actor_member is None or not actor_member.is_active:
            raise AuthorizationError("Active organization membership is required", code="tenant_unverified")
        return org, actor_member, TenantContext.verified(org.organization_id, source="server_membership")

    def issue_invitation(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        invited_email: str,
        role: MemberRole | str = MemberRole.MEMBER,
        invited_by_name: str = "Workspace Admin",
        ttl_hours: int | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> IssuedInvitationResult:
        ts = now or datetime.now(timezone.utc)
        org, actor_member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=actor_member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_INVITE_CREATE,
            now=ts,
        )
        normalized_email = normalize_invite_email(invited_email)
        parsed_role = parse_member_role(role)
        if parsed_role == MemberRole.OWNER:
            raise DomainRuleError(
                "Organization invitations cannot assign OWNER directly",
                code="invite_owner_forbidden",
            )

        active_members = self._membership_repo.count_active_members(org.organization_id)
        pending_invites = self._invite_repo.count_pending_for_org(org.organization_id)
        if pending_invites >= self._entitlement.max_pending_invites:
            raise DomainRuleError(
                f"Organization pending invitation limit ({self._entitlement.max_pending_invites}) reached",
                code="pending_invite_limit_reached",
            )
        SeatUsageSummary(
            active_members=active_members,
            pending_invites=pending_invites,
            max_seats=self._entitlement.max_seats,
        ).ensure_seat_available(1)

        effective_ttl = ttl_hours if ttl_hours is not None else self._default_ttl_hours
        if effective_ttl < 1 or effective_ttl > 720:
            raise ValidationError("Invitation ttl_hours must be between 1 and 720")

        raw_token = generate_invite_token()
        token_hash = hash_invite_token(raw_token=raw_token, pepper=self._invite_pepper)
        entity = OrganizationInviteEntity(
            invite_id=f"oinv_{uuid.uuid4().hex[:16]}",
            organization_id=org.organization_id,
            invited_email=normalized_email,
            role=parsed_role,
            token_hash=token_hash,
            status=InvitationStatus.PENDING,
            invited_by_user_id=principal.user_id or "",
            created_at=ts,
            expires_at=ts + timedelta(hours=effective_ttl),
            updated_at=ts,
            last_sent_at=ts,
            resend_count=0,
            max_resends=self._max_resends,
        )
        created = self._invite_repo.create(entity)
        delivered = False
        if self._delivery_port is not None:
            delivered = bool(
                self._delivery_port.send_organization_invite(
                    invitation=created,
                    organization_name=org.display_name,
                    raw_token=raw_token,
                    invited_by_name=invited_by_name,
                )
            )

        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.INVITE_CREATED,
                actor_user_id=principal.user_id or "",
                target_resource_id=created.invite_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"invited_email": normalized_email, "role": created.role.value, "delivered": delivered},
            )
        )
        return IssuedInvitationResult(invitation=created, raw_token=raw_token, delivered=delivered)

    def list_org_invitations(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        page: int = 1,
        page_size: int = 20,
        now: datetime | None = None,
    ) -> PageResult[OrganizationInviteEntity]:
        ts = now or datetime.now(timezone.utc)
        org, actor_member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=actor_member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_INVITE_LIST,
            allow_non_active_org=True,
            now=ts,
        )
        return self._invite_repo.list_pending_for_org(org.organization_id, page=page, page_size=page_size)

    def list_my_pending_invitations(
        self,
        *,
        actor_email: str,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[OrganizationInviteEntity]:
        normalized = normalize_invite_email(actor_email)
        return self._invite_repo.list_pending_for_email(normalized, page=page, page_size=page_size)

    def resend_invitation(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        invite_id: str,
        invited_by_name: str = "Workspace Admin",
        ttl_hours: int | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> IssuedInvitationResult:
        ts = now or datetime.now(timezone.utc)
        org, actor_member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=actor_member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_INVITE_CREATE,
            now=ts,
        )
        invite = self._invite_repo.get_invite_by_id(org.organization_id, invite_id)
        if invite is None:
            raise NotFoundError("Organization invitation not found", code="invite_not_found")

        raw_token = generate_invite_token()
        new_hash = hash_invite_token(raw_token=raw_token, pepper=self._invite_pepper)
        resent = invite.resend(
            new_token_hash=new_hash,
            now=ts,
            ttl_hours=ttl_hours if ttl_hours is not None else self._default_ttl_hours,
            cooldown_seconds=self._resend_cooldown_seconds,
        )
        saved = self._invite_repo.save_transition(resent, expected_version=invite.version)
        delivered = False
        if self._delivery_port is not None:
            delivered = bool(
                self._delivery_port.send_organization_invite(
                    invitation=saved,
                    organization_name=org.display_name,
                    raw_token=raw_token,
                    invited_by_name=invited_by_name,
                )
            )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.INVITE_RESENT,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.invite_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"invited_email": saved.invited_email, "resend_count": saved.resend_count},
            )
        )
        return IssuedInvitationResult(invitation=saved, raw_token=raw_token, delivered=delivered)

    def revoke_invitation(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        invite_id: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationInviteEntity:
        ts = now or datetime.now(timezone.utc)
        org, actor_member, tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        require_tenant_permission(
            principal=principal,
            organization=org,
            membership=actor_member,
            tenant_context=tenant_ctx,
            permission=Permission.ORGANIZATION_INVITE_REVOKE,
            allow_non_active_org=True,
            now=ts,
        )
        invite = self._invite_repo.get_invite_by_id(org.organization_id, invite_id)
        if invite is None:
            raise NotFoundError("Organization invitation not found", code="invite_not_found")
        revoked = invite.revoke(actor_user_id=principal.user_id or "", now=ts, organization=org)
        saved = self._invite_repo.save_transition(
            revoked,
            expected_version=invite.version,
            expected_status=InvitationStatus.PENDING,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.INVITE_REVOKED,
                actor_user_id=principal.user_id or "",
                target_resource_id=saved.invite_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"invited_email": saved.invited_email},
            )
        )
        return saved

    def accept_invitation(
        self,
        *,
        actor_user_id: str,
        actor_email: str,
        raw_token: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> AcceptedInvitationResult:
        ts = now or datetime.now(timezone.utc)
        token_hash = hash_invite_token(raw_token=raw_token, pepper=self._invite_pepper)
        invite = self._invite_repo.get_by_token_hash(token_hash)
        if invite is None:
            raise NotFoundError("Organization invitation not found or invalid", code="invite_not_found")

        org = self._org_repo.get_by_id(invite.organization_id)
        if org is None:
            raise NotFoundError("Target organization not found", code="organization_not_found")

        existing_member = self._membership_repo.get_by_org_and_user(org.organization_id, actor_user_id)
        if existing_member is not None:
            if existing_member.status == MemberStatus.ACTIVE:
                raise DuplicateResourceError("User is already an active member of this organization", code="already_org_member")
            if existing_member.status == MemberStatus.SUSPENDED:
                raise DomainRuleError("Suspended membership cannot accept new invitations", code="member_suspended_in_org")

        accepted_invite = invite.accept(
            actor_user_id=actor_user_id,
            actor_email=actor_email,
            now=ts,
            organization=org,
        )
        active_members = self._membership_repo.count_active_members(org.organization_id)
        SeatUsageSummary(
            active_members=active_members,
            pending_invites=0,
            max_seats=self._entitlement.max_seats,
        ).ensure_seat_available(1)

        saved_invite = self._invite_repo.save_transition(
            accepted_invite,
            expected_version=invite.version,
            expected_status=InvitationStatus.PENDING,
        )
        member = OrganizationMemberEntity(
            member_id=f"mem_{uuid.uuid4().hex[:16]}",
            organization_id=org.organization_id,
            user_id=actor_user_id.strip(),
            role=saved_invite.role,
            status=MemberStatus.ACTIVE,
            joined_at=ts,
            updated_at=ts,
            join_method=JoinMethod.INVITATION,
            invited_by_user_id=saved_invite.invited_by_user_id,
            version=(existing_member.version + 1) if existing_member is not None else 1,
        )
        try:
            saved_member = self._membership_repo.add_member(member)
        except Exception:
            # Revert invite transition only if we hold the winning accepted version
            try:
                self._invite_repo.save_transition(
                    invite,
                    expected_version=saved_invite.version,
                    expected_status=InvitationStatus.ACCEPTED,
                )
            except ConflictError:
                pass
            raise

        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.INVITE_ACCEPTED,
                actor_user_id=actor_user_id,
                target_user_id=actor_user_id,
                target_resource_id=saved_invite.invite_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"role": saved_member.role.value},
            )
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.MEMBER_JOINED,
                actor_user_id=actor_user_id,
                target_user_id=actor_user_id,
                target_resource_id=saved_member.member_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"join_method": JoinMethod.INVITATION.value, "role": saved_member.role.value},
            )
        )
        return AcceptedInvitationResult(invitation=saved_invite, membership=saved_member, organization=org)

    def reject_invitation(
        self,
        *,
        actor_user_id: str,
        actor_email: str,
        raw_token: str | None = None,
        organization_id: str | None = None,
        invite_id: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationInviteEntity:
        ts = now or datetime.now(timezone.utc)
        invite: OrganizationInviteEntity | None = None
        if raw_token and raw_token.strip():
            token_hash = hash_invite_token(raw_token=raw_token, pepper=self._invite_pepper)
            invite = self._invite_repo.get_by_token_hash(token_hash)
        elif organization_id and invite_id:
            invite = self._invite_repo.get_invite_by_id(organization_id, invite_id)
        else:
            raise ValidationError("Either invitation token or organization_id + invite_id is required")

        if invite is None:
            raise NotFoundError("Organization invitation not found", code="invite_not_found")

        rejected = invite.reject(actor_email=actor_email, now=ts)
        saved = self._invite_repo.save_transition(
            rejected,
            expected_version=invite.version,
            expected_status=InvitationStatus.PENDING,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved.organization_id,
                event_type=OrgAuditEventType.INVITE_REJECTED,
                actor_user_id=actor_user_id,
                target_user_id=actor_user_id,
                target_resource_id=saved.invite_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"invited_email": saved.invited_email},
            )
        )
        return saved
