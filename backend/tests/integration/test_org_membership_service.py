"""Integration tests for MembershipManagementService covering listing, roles, removals, leave, and transfer."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.organizations.domain import OrganizationType
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.membership_service import MembershipManagementService
from app.shared.errors import AuthorizationError, DomainRuleError


def _now() -> datetime:
    return datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)


def _setup(db):
    ensure_indexes(db)
    org_repo = MongoOrganizationRepository(db)
    mem_repo = MongoMembershipRepository(db)
    audit_repo = MongoOrgAuditRepository(db)
    lifecycle = OrganizationLifecycleService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        settings_repo=MongoOrganizationSettingsRepository(db),
        stats_repo=MongoScopedResourceStatsRepository(db),
        audit_repo=audit_repo,
    )
    svc = MembershipManagementService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        audit_repo=audit_repo,
    )
    t0 = _now()
    owner_p = PolicyPrincipal.from_legacy_user(user_id="u-owner", role="CLIENT")
    view = lifecycle.create_organization(
        principal=owner_p,
        display_name="Matale Trade",
        org_type=OrganizationType.SMB,
        now=t0,
    )
    org_id = view.organization.organization_id
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem-admin",
            organization_id=org_id,
            user_id="u-admin",
            role=MemberRole.ADMIN,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
        )
    )
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem-staff",
            organization_id=org_id,
            user_id="u-staff",
            role=MemberRole.MEMBER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
        )
    )
    return svc, org_id, owner_p, audit_repo


def test_membership_list_role_update_removal_leave_and_transfer(isolated_mongo_db) -> None:
    svc, org_id, owner_p, audit_repo = _setup(isolated_mongo_db)
    admin_p = PolicyPrincipal.from_legacy_user(user_id="u-admin", role="CLIENT")
    staff_p = PolicyPrincipal.from_legacy_user(user_id="u-staff", role="WORKER")
    outsider_p = PolicyPrincipal.from_legacy_user(user_id="u-outsider", role="CLIENT")
    t0 = _now()

    page1 = svc.list_members(principal=staff_p, organization_id=org_id, page=1, page_size=2, now=t0)
    assert page1.total == 3 and len(page1.items) == 2

    with pytest.raises(AuthorizationError):
        svc.list_members(principal=outsider_p, organization_id=org_id, now=t0)

    # Member cannot promote self; admin can update member -> viewer; admin cannot promote anyone to owner
    with pytest.raises(AuthorizationError):
        svc.change_member_role(principal=staff_p, organization_id=org_id, member_id="mem-staff", new_role=MemberRole.ADMIN, now=t0)
    with pytest.raises(AuthorizationError):
        svc.change_member_role(principal=admin_p, organization_id=org_id, member_id="mem-staff", new_role=MemberRole.OWNER, now=t0)

    demoted = svc.change_member_role(
        principal=admin_p,
        organization_id=org_id,
        member_id="mem-staff",
        new_role=MemberRole.VIEWER,
        now=t0 + timedelta(minutes=2),
    )
    assert demoted.role == MemberRole.VIEWER

    # Sole owner cannot be removed or leave
    owner_row = svc.list_members(principal=owner_p, organization_id=org_id, role=MemberRole.OWNER).items[0]
    with pytest.raises(DomainRuleError) as leave_err:
        svc.leave_organization(principal=owner_p, organization_id=org_id, now=t0 + timedelta(minutes=3))
    assert leave_err.value.code == "last_owner_protected"
    with pytest.raises(DomainRuleError):
        svc.change_member_role(
            principal=owner_p,
            organization_id=org_id,
            member_id=owner_row.member_id,
            new_role=MemberRole.ADMIN,
            now=t0 + timedelta(minutes=3),
        )

    # Transfer ownership atomically from u-owner -> u-admin
    with pytest.raises(AuthorizationError):
        svc.transfer_ownership(principal=admin_p, organization_id=org_id, target_member_id="mem-staff", now=t0)

    saved_org, prev_owner_row, new_owner_row = svc.transfer_ownership(
        principal=owner_p,
        organization_id=org_id,
        target_member_id="mem-admin",
        now=t0 + timedelta(minutes=5),
    )
    assert saved_org.owner_user_id == "u-admin"
    assert prev_owner_row.role == MemberRole.ADMIN
    assert new_owner_row.role == MemberRole.OWNER

    # Previous owner can now voluntarily leave, and new owner can remove mem-staff
    left_prev = svc.leave_organization(principal=owner_p, organization_id=org_id, now=t0 + timedelta(minutes=6))
    assert left_prev.status == MemberStatus.REMOVED
    removed_staff = svc.remove_member(
        principal=admin_p,
        organization_id=org_id,
        member_id="mem-staff",
        now=t0 + timedelta(minutes=7),
    )
    assert removed_staff.status == MemberStatus.REMOVED
    assert audit_repo.count_events_for_org(org_id) == 5
