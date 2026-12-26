"""Pure application use cases for multi-tenant organization operations."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from app.modules.authorization.scope import TenantContext
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType, OrgAuditRepository
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus
from app.modules.organizations.membership import OrganizationMemberEntity
from app.modules.organizations.rbac import TENANT_ROLE_PERMISSIONS
from app.modules.organizations.repositories import MembershipRepository, OrganizationRepository
from app.shared.errors import AuthorizationError


@dataclass(frozen=True)
class WorkspaceSwitchResult:
    """Authoritative result of selecting personal mode or switching into an active organization."""

    mode: Literal["personal", "organization"]
    organization: OrganizationEntity | None
    membership: OrganizationMemberEntity | None
    tenant_context: TenantContext
    effective_permissions: tuple[str, ...]


class OrganizationSwitchService:
    """Server-verified workspace selector switching between personal mode and an active organization."""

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
        except Exception:  # noqa: BLE001
            return

    def switch_workspace(
        self,
        *,
        actor_user_id: str,
        organization_id: str | None,
        correlation_id: str | None = None,
        now: datetime | None = None,
    ) -> WorkspaceSwitchResult:
        ts = now or datetime.now(timezone.utc)
        cleaned_org = (organization_id or "").strip()
        if not cleaned_org:
            return WorkspaceSwitchResult(
                mode="personal",
                organization=None,
                membership=None,
                tenant_context=TenantContext(
                    organization_id=None,
                    verified_by_server=False,
                    source="personal_mode",
                ),
                effective_permissions=(),
            )

        org = self._org_repo.get_by_id(cleaned_org)
        if org is None or org.status == OrganizationStatus.ARCHIVED:
            if org is not None:
                self._safe_audit(
                    OrgAuditEvent(
                        event_id=f"oae_{uuid.uuid4().hex}",
                        organization_id=org.organization_id,
                        event_type=OrgAuditEventType.TENANT_CONTEXT_DENIED,
                        actor_user_id=actor_user_id,
                        target_resource_id=org.organization_id,
                        scope_source="switch_denied_archived",
                        correlation_id=correlation_id,
                        occurred_at=ts,
                    )
                )
            raise AuthorizationError(
                "Target organization does not exist or is archived",
                code="tenant_unverified",
            )

        member = self._membership_repo.get_by_org_and_user(org.organization_id, actor_user_id)
        if member is None or not member.is_active:
            self._safe_audit(
                OrgAuditEvent(
                    event_id=f"oae_{uuid.uuid4().hex}",
                    organization_id=org.organization_id,
                    event_type=OrgAuditEventType.TENANT_CONTEXT_DENIED,
                    actor_user_id=actor_user_id,
                    target_resource_id=org.organization_id,
                    scope_source="switch_denied_non_member",
                    correlation_id=correlation_id,
                    occurred_at=ts,
                )
            )
            raise AuthorizationError(
                "Workspace switch denied: active organization membership required",
                code="tenant_unverified",
            )

        self._safe_audit(
            OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=org.organization_id,
                event_type=OrgAuditEventType.TENANT_CONTEXT_SWITCHED,
                actor_user_id=actor_user_id,
                target_resource_id=member.member_id,
                scope_source="server_membership",
                correlation_id=correlation_id,
                occurred_at=ts,
                metadata={"role": member.role.value, "status": org.status.value},
            )
        )
        return WorkspaceSwitchResult(
            mode="organization",
            organization=org,
            membership=member,
            tenant_context=TenantContext.verified(org.organization_id, source="server_membership"),
            effective_permissions=tuple(sorted(p.value for p in TENANT_ROLE_PERMISSIONS[member.role])),
        )
