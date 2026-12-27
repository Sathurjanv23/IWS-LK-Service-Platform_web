"""Application service managing organization member listings, role updates, removals, leave, and owner transfer."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.modules.authorization.domain import Permission
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType, OrgAuditRepository
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.membership import (
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
    parse_member_role,
    prepare_ownership_transfer,
    validate_member_leave,
    validate_member_removal,
    validate_role_binding_change,
)
from app.modules.organizations.rbac import require_tenant_permission
from app.modules.organizations.repositories import (
    MembershipRepository,
    OrganizationMembershipQuery,
    OrganizationRepository,
)
from app.shared.errors import AuthorizationError, DomainRuleError, NotFoundError
from app.shared.pagination import PageResult

logger = logging.getLogger(__name__)


class MembershipManagementService:
    """Use cases governing intra-tenant membership lifecycle and ownership safety."""

    def __init__(
        self,
        *,
        org_repo: OrganizationRepository,
        membership_repo: MembershipRepository,
        audit_repo: OrgAuditRepository | None = None,
    ) -> None:
        self._org_repo = org_repo
        self._membership_repo = membership_repo
        self._audit_repo = audit_repo

    def _safe_audit(self, event: OrgAuditEvent) -> None:
        if self._audit_repo is None:
            return
        try:
            self._audit_repo.append_event(event)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed writing membership audit event %s: %s", event.event_type.value, exc)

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

    def list_members(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        page: int = 1,
        page_size: int = 20,
        status: MemberStatus | str | None = MemberStatus.ACTIVE,
        role: MemberRole | str | None = None,
        now: datetime | None = None,
    ) -> PageResult[OrganizationMemberEntity]:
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
            permission=Permission.ORGANIZATION_MEMBER_LIST,
            allow_non_active_org=True,
            now=ts,
        )
        query = OrganizationMembershipQuery(
            organization_id=org.organization_id,
            page=page,
            page_size=page_size,
            status=status,  # type: ignore[arg-type]
            role=role,  # type: ignore[arg-type]
        )
        return self._membership_repo.list_by_org(query)

    def change_member_role(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        member_id: str,
        new_role: MemberRole | str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationMemberEntity:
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
            permission=Permission.ORGANIZATION_MEMBER_UPDATE,
            now=ts,
        )
        target_member = self._membership_repo.get_member_by_id(org.organization_id, member_id)
        if target_member is None:
            raise NotFoundError("Organization member not found", code="member_not_found")

        parsed_role = parse_member_role(new_role)
        roster = self._membership_repo.list_all_for_org(org.organization_id)
        validate_role_binding_change(
            roster,
            actor_member=actor_member,
            target_member=target_member,
            new_role=parsed_role,
            organization=org,
        )
        updated_member = target_member.with_role(role=parsed_role, now=ts)
        require_other_owner = target_member.is_active_owner and parsed_role != MemberRole.OWNER
        saved = self._membership_repo.update_member_with_last_owner_guard(
            updated_member,
            expected_version=target_member.version,
            require_other_owner_if_leaving_owner=require_other_owner,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.MEMBER_ROLE_CHANGED,
                actor_user_id=principal.user_id or "",
                target_user_id=saved.user_id,
                target_resource_id=saved.member_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"previous_role": target_member.role.value, "new_role": saved.role.value},
            )
        )
        return saved

    def remove_member(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        member_id: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationMemberEntity:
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
            permission=Permission.ORGANIZATION_MEMBER_DELETE,
            now=ts,
        )
        target_member = self._membership_repo.get_member_by_id(org.organization_id, member_id)
        if target_member is None:
            raise NotFoundError("Organization member not found", code="member_not_found")
        if target_member.member_id == actor_member.member_id:
            raise DomainRuleError(
                "Use organization leave endpoint to step down from your own membership",
                code="use_leave_for_self",
            )

        roster = self._membership_repo.list_all_for_org(org.organization_id)
        validate_member_removal(
            roster,
            actor_member=actor_member,
            target_member=target_member,
            organization=org,
        )
        removed = target_member.mark_removed(now=ts)
        saved = self._membership_repo.update_member_with_last_owner_guard(
            removed,
            expected_version=target_member.version,
            require_other_owner_if_leaving_owner=target_member.is_active_owner,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.MEMBER_REMOVED,
                actor_user_id=principal.user_id or "",
                target_user_id=saved.user_id,
                target_resource_id=saved.member_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"removed_role": target_member.role.value},
            )
        )
        return saved

    def leave_organization(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> OrganizationMemberEntity:
        ts = now or datetime.now(timezone.utc)
        org, actor_member, _tenant_ctx = self._load_actor_workspace(
            organization_id=organization_id,
            actor_user_id=principal.user_id or "",
        )
        roster = self._membership_repo.list_all_for_org(org.organization_id)
        validate_member_leave(roster, member=actor_member, organization=org)
        left_member = actor_member.mark_removed(now=ts)
        saved = self._membership_repo.update_member_with_last_owner_guard(
            left_member,
            expected_version=actor_member.version,
            require_other_owner_if_leaving_owner=actor_member.is_active_owner,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.MEMBER_LEFT,
                actor_user_id=principal.user_id or "",
                target_user_id=saved.user_id,
                target_resource_id=saved.member_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"previous_role": actor_member.role.value},
            )
        )
        return saved

    def transfer_ownership(
        self,
        *,
        principal: PolicyPrincipal,
        organization_id: str,
        target_member_id: str | None = None,
        target_user_id: str | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, OrganizationMemberEntity]:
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
            permission=Permission.ORGANIZATION_MEMBER_TRANSFER,
            now=ts,
        )
        target_member: OrganizationMemberEntity | None = None
        if target_member_id and target_member_id.strip():
            target_member = self._membership_repo.get_member_by_id(org.organization_id, target_member_id.strip())
        elif target_user_id and target_user_id.strip():
            target_member = self._membership_repo.get_by_org_and_user(org.organization_id, target_user_id.strip())
        if target_member is None:
            raise NotFoundError("Target organization member not found for ownership transfer", code="member_not_found")

        roster = self._membership_repo.list_all_for_org(org.organization_id)
        next_org, next_prev_owner, next_new_owner = prepare_ownership_transfer(
            organization=org,
            members=roster,
            current_owner_member=actor_member,
            target_member=target_member,
            now=ts,
        )
        saved_org, saved_prev, saved_new = self._membership_repo.transfer_ownership_atomic(
            organization=next_org,
            expected_org_version=org.version,
            prev_owner=next_prev_owner,
            expected_prev_version=actor_member.version,
            new_owner=next_new_owner,
            expected_new_version=target_member.version,
        )
        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=saved_org.organization_id,
                event_type=OrgAuditEventType.OWNERSHIP_TRANSFERRED,
                actor_user_id=principal.user_id or "",
                target_user_id=saved_new.user_id,
                target_resource_id=saved_new.member_id,
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"previous_owner_user_id": actor_member.user_id, "new_owner_user_id": saved_new.user_id},
            )
        )
        return saved_org, saved_prev, saved_new
