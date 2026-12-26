"""Integration & concurrency tests for MongoInvitationRepository."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.invitations import (
    InvitationStatus,
    OrganizationInviteEntity,
    generate_invite_token,
    hash_invite_token,
)
from app.modules.organizations.membership import MemberRole
from app.shared.errors import ConflictError, DuplicateResourceError

_PEPPER = "test-invite-pepper-key-at-least-32-chars"


def _now() -> datetime:
    return datetime(2026, 12, 26, 18, 0, tzinfo=timezone.utc)


def _org(org_id: str) -> OrganizationEntity:
    ts = _now()
    return OrganizationEntity(
        organization_id=org_id,
        slug=f"slug-{org_id}",
        display_name=f"Org {org_id}",
        legal_name=f"Org {org_id} Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=ts,
        updated_at=ts,
    )


def _invite(invite_id: str, org_id: str, email: str) -> OrganizationInviteEntity:
    ts = _now()
    return OrganizationInviteEntity(
        invite_id=invite_id,
        organization_id=org_id,
        invited_email=email,
        role=MemberRole.MEMBER,
        token_hash=hash_invite_token(raw_token=generate_invite_token(), pepper=_PEPPER),
        status=InvitationStatus.PENDING,
        invited_by_user_id="u-owner",
        created_at=ts,
        expires_at=ts + timedelta(hours=48),
        updated_at=ts,
        last_sent_at=ts,
    )


def test_multi_org_same_email_sparse_uniqueness_and_reinvite_after_revoke(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    repo = MongoInvitationRepository(isolated_mongo_db)
    t0 = _now()
    org_a = _org("org-a")

    inv_a1 = _invite("inv-a1", "org-a", "worker@iws.lk")
    inv_b1 = _invite("inv-b1", "org-b", "worker@iws.lk")
    repo.create(inv_a1)
    repo.create(inv_b1)

    with pytest.raises(DuplicateResourceError):
        repo.create(_invite("inv-a2", "org-a", "WORKER@iws.lk"))

    assert repo.list_pending_for_email("worker@iws.lk").total == 2
    assert repo.count_pending_for_org("org-a") == 1
    assert repo.get_by_token_hash(inv_a1.token_hash) == inv_a1

    # Revoking frees active_pending_key so org-a can invite worker@iws.lk again
    revoked = inv_a1.revoke(actor_user_id="u-owner", now=t0 + timedelta(minutes=5), organization=org_a)
    saved_revoked = repo.save_transition(revoked, expected_version=1, expected_status=InvitationStatus.PENDING)
    assert saved_revoked.status == InvitationStatus.REVOKED
    assert repo.count_pending_for_org("org-a") == 0

    reinvited = repo.create(_invite("inv-a3", "org-a", "worker@iws.lk"))
    assert repo.get_invite_by_id("org-a", "inv-a3") == reinvited


def test_simultaneous_invite_acceptance_allows_only_single_winner(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    repo = MongoInvitationRepository(isolated_mongo_db)
    t0 = _now()
    org_a = _org("org-a")

    inv = _invite("inv-race", "org-a", "race@iws.lk")
    repo.create(inv)

    def _try_accept(_idx: int) -> str:
        accepted = inv.accept(
            actor_user_id="u-race",
            actor_email="race@iws.lk",
            now=t0 + timedelta(minutes=1),
            organization=org_a,
        )
        try:
            repo.save_transition(
                accepted,
                expected_version=1,
                expected_status=InvitationStatus.PENDING,
            )
            return "accepted"
        except ConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_try_accept, range(4)))

    assert results.count("accepted") == 1
    assert results.count("conflict") == 3
