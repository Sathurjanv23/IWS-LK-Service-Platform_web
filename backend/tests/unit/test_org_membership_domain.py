"""Unit tests for organization membership invariants, join/leave/removal rules, and last-owner protection."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.membership import (
    JoinMethod,
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
    prepare_ownership_transfer,
    validate_member_join,
    validate_member_leave,
    validate_member_removal,
    validate_role_binding_change,
)
from app.shared.errors import AuthorizationError, DomainRuleError, DuplicateResourceError


def _now() -> datetime:
    return datetime(2026, 12, 26, 11, 0, tzinfo=timezone.utc)


def _org(status: OrganizationStatus = OrganizationStatus.ACTIVE) -> OrganizationEntity:
    ts = _now()
    return OrganizationEntity(
        organization_id="org-1",
        slug="ceylon-care",
        display_name="Ceylon Care",
        legal_name="Ceylon Care (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=status,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=ts,
        updated_at=ts,
    )


def _member(member_id: str, user_id: str, role: MemberRole, *, status: MemberStatus = MemberStatus.ACTIVE, org_id: str = "org-1") -> OrganizationMemberEntity:
    ts = _now()
    return OrganizationMemberEntity(
        member_id=member_id,
        organization_id=org_id,
        user_id=user_id,
        role=role,
        status=status,
        joined_at=ts,
        updated_at=ts,
        join_method=JoinMethod.CREATOR if role == MemberRole.OWNER else JoinMethod.INVITATION,
    )


def test_join_validation_blocks_duplicates_suspended_orgs_and_suspended_members():
    org = _org()
    owner = _member("m1", "u-owner", MemberRole.OWNER)
    suspended_m = _member("m2", "u-susp", MemberRole.MEMBER, status=MemberStatus.SUSPENDED)
    removed_m = _member("m3", "u-rejoin", MemberRole.MEMBER, status=MemberStatus.REMOVED)
    roster = [owner, suspended_m, removed_m]

    validate_member_join(roster, organization=org, user_id="u-new", join_method=JoinMethod.INVITATION)
    validate_member_join(roster, organization=org, user_id="u-rejoin", join_method=JoinMethod.INVITATION)

    with pytest.raises(DuplicateResourceError):
        validate_member_join(roster, organization=org, user_id="u-owner", join_method=JoinMethod.INVITATION)

    with pytest.raises(DomainRuleError) as susp_err:
        validate_member_join(roster, organization=org, user_id="u-susp", join_method=JoinMethod.INVITATION)
    assert susp_err.value.code == "member_suspended_in_org"

    with pytest.raises(DomainRuleError):
        validate_member_join(roster, organization=_org(OrganizationStatus.SUSPENDED), user_id="u-new2", join_method=JoinMethod.INVITATION)


def test_last_owner_protection_blocks_demotion_removal_and_voluntary_leave():
    org = _org()
    owner = _member("m1", "u-owner", MemberRole.OWNER)
    admin = _member("m2", "u-admin", MemberRole.ADMIN)
    worker = _member("m3", "u-worker", MemberRole.MEMBER)
    roster = [owner, admin, worker]

    with pytest.raises(DomainRuleError) as demote_err:
        validate_role_binding_change(roster, actor_member=owner, target_member=owner, new_role=MemberRole.ADMIN, organization=org)
    assert demote_err.value.code == "last_owner_protected"

    with pytest.raises(DomainRuleError) as remove_err:
        validate_member_removal(roster, actor_member=owner, target_member=owner, organization=org)
    assert remove_err.value.code == "last_owner_protected"

    with pytest.raises(DomainRuleError) as leave_err:
        validate_member_leave(roster, member=owner, organization=org)
    assert leave_err.value.code == "last_owner_protected"

    # Non-owner leave succeeds
    validate_member_leave(roster, member=worker, organization=org)

    # Second owner allows demotion/removal of first
    co_owner = _member("m4", "u-co", MemberRole.OWNER)
    validate_member_leave([owner, co_owner], member=owner, organization=org)


def test_role_hierarchy_cross_tenant_block_and_atomic_owner_transfer():
    org = _org()
    owner = _member("m1", "u-owner", MemberRole.OWNER)
    admin = _member("m2", "u-admin", MemberRole.ADMIN)
    viewer = _member("m3", "u-viewer", MemberRole.VIEWER)
    foreign_admin = _member("m9", "u-foreign", MemberRole.ADMIN, org_id="org-other")
    roster = [owner, admin, viewer]

    with pytest.raises(AuthorizationError):
        validate_role_binding_change(roster, actor_member=admin, target_member=viewer, new_role=MemberRole.OWNER, organization=org)

    with pytest.raises(AuthorizationError):
        validate_role_binding_change(roster, actor_member=viewer, target_member=admin, new_role=MemberRole.VIEWER, organization=org)

    with pytest.raises(AuthorizationError):
        validate_member_removal(roster, actor_member=admin, target_member=owner, organization=org)

    with pytest.raises(AuthorizationError) as cross_err:
        validate_member_removal(roster, actor_member=foreign_admin, target_member=viewer, organization=org)
    assert cross_err.value.code == "cross_tenant_denied"

    next_org, prev_owner_next, new_owner_next = prepare_ownership_transfer(
        organization=org,
        members=roster,
        current_owner_member=owner,
        target_member=admin,
        now=_now() + timedelta(minutes=10),
    )
    assert next_org.owner_user_id == "u-admin"
    assert next_org.version == 2
    assert prev_owner_next.role == MemberRole.ADMIN
    assert new_owner_next.role == MemberRole.OWNER
