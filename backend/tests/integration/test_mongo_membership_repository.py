"""Integration & concurrency tests for MongoMembershipRepository and last-owner protection."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import (
    JoinMethod,
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
    prepare_ownership_transfer,
)
from app.modules.organizations.repositories import OrganizationMembershipQuery
from app.shared.errors import ConflictError, DomainRuleError, DuplicateResourceError


def _now() -> datetime:
    return datetime(2026, 12, 26, 17, 0, tzinfo=timezone.utc)


def test_mongo_membership_crud_rejoin_and_owner_transfer(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    org_repo = MongoOrganizationRepository(isolated_mongo_db)
    mem_repo = MongoMembershipRepository(isolated_mongo_db)
    t0 = _now()

    org = OrganizationEntity(
        organization_id="org-m1",
        slug="kandy-grid",
        display_name="Kandy Grid",
        legal_name="Kandy Grid (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u1",
        created_by_user_id="u1",
        created_at=t0,
        updated_at=t0,
    )
    owner = OrganizationMemberEntity(
        member_id="mem-1",
        organization_id="org-m1",
        user_id="u1",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    org_repo.create_with_owner_membership(
        organization=org,
        owner_membership=owner,
        settings=OrganizationSettings(organization_id="org-m1", updated_at=t0),
    )

    m2 = OrganizationMemberEntity(
        member_id="mem-2",
        organization_id="org-m1",
        user_id="u2",
        role=MemberRole.ADMIN,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
    )
    mem_repo.add_member(m2)
    with pytest.raises(DuplicateResourceError):
        mem_repo.add_member(m2)

    assert mem_repo.count_active_members("org-m1") == 2
    assert mem_repo.list_by_org(OrganizationMembershipQuery(organization_id="org-m1")).total == 2

    # Sole owner cannot be removed
    with pytest.raises(DomainRuleError) as last_err:
        mem_repo.update_member_with_last_owner_guard(
            owner.mark_removed(now=t0 + timedelta(minutes=1)),
            expected_version=1,
            require_other_owner_if_leaving_owner=True,
        )
    assert last_err.value.code == "last_owner_protected"

    # Transfer ownership atomically from u1 -> u2
    next_org, prev_next, new_next = prepare_ownership_transfer(
        organization=org,
        members=[owner, m2],
        current_owner_member=owner,
        target_member=m2,
        now=t0 + timedelta(minutes=2),
    )
    saved_org, saved_prev, saved_new = mem_repo.transfer_ownership_atomic(
        organization=next_org,
        expected_org_version=1,
        prev_owner=prev_next,
        expected_prev_version=1,
        new_owner=new_next,
        expected_new_version=1,
    )
    assert saved_org.owner_user_id == "u2"
    assert saved_prev.role == MemberRole.ADMIN
    assert saved_new.role == MemberRole.OWNER

    # Remove u1 then re-add u1 cleanly
    removed_prev = mem_repo.update_member_with_last_owner_guard(
        saved_prev.mark_removed(now=t0 + timedelta(minutes=3)),
        expected_version=saved_prev.version,
        require_other_owner_if_leaving_owner=False,
    )
    assert removed_prev.status == MemberStatus.REMOVED
    rejoined = mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem-new-ignored-on-rejoin",
            organization_id="org-m1",
            user_id="u1",
            role=MemberRole.MEMBER,
            status=MemberStatus.ACTIVE,
            joined_at=t0 + timedelta(minutes=4),
            updated_at=t0 + timedelta(minutes=4),
            version=removed_prev.version + 1,
        )
    )
    assert rejoined.status == MemberStatus.ACTIVE and rejoined.role == MemberRole.MEMBER


def test_concurrent_co_owner_removal_preserves_at_least_one_owner(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    org_repo = MongoOrganizationRepository(isolated_mongo_db)
    mem_repo = MongoMembershipRepository(isolated_mongo_db)
    t0 = _now()

    org = OrganizationEntity(
        organization_id="org-race",
        slug="race-org",
        display_name="Race Org",
        legal_name="Race Org",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="owner-a",
        created_by_user_id="owner-a",
        created_at=t0,
        updated_at=t0,
    )
    owner_a = OrganizationMemberEntity(
        member_id="ma",
        organization_id="org-race",
        user_id="owner-a",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    owner_b = OrganizationMemberEntity(
        member_id="mb",
        organization_id="org-race",
        user_id="owner-b",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
    )
    org_repo.create_with_owner_membership(
        organization=org,
        owner_membership=owner_a,
        settings=OrganizationSettings(organization_id="org-race", updated_at=t0),
    )
    mem_repo.add_member(owner_b)

    def _remove(target: OrganizationMemberEntity) -> str:
        try:
            mem_repo.update_member_with_last_owner_guard(
                target.mark_removed(now=t0 + timedelta(minutes=1)),
                expected_version=1,
                require_other_owner_if_leaving_owner=True,
            )
            return "removed"
        except (DomainRuleError, ConflictError):
            return "blocked"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_remove, [owner_a, owner_b]))

    assert outcomes.count("removed") == 1
    assert outcomes.count("blocked") == 1
    assert mem_repo.count_active_owners("org-race") == 1
