"""Integration tests for InvitationWorkflowService, multi-org same-email flows, CAS replay lock, and delivery port."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.infrastructure.messaging.org_invite_delivery import SmtpInviteDeliveryAdapter
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.organizations.domain import OrganizationType
from app.modules.organizations.entitlements import TenantEntitlement
from app.modules.organizations.invitation_service import InvitationWorkflowService
from app.modules.organizations.invitations import InvitationStatus, OrganizationInviteEntity
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole
from app.shared.errors import AuthorizationError, ConflictError, DomainRuleError, RateLimitError

_PEPPER = "test-org-invite-pepper-key-32chars"


def _now() -> datetime:
    return datetime(2026, 12, 27, 11, 0, tzinfo=timezone.utc)


def _setup(db, *, max_seats: int = 10):
    ensure_indexes(db)
    dispatched: list[dict[str, str]] = []

    def _fake_sender(*, to_email: str, subject: str, body: str, raise_on_error: bool = False) -> bool:
        dispatched.append({"to_email": to_email, "subject": subject, "body": body})
        return True

    delivery = SmtpInviteDeliveryAdapter(
        frontend_url="http://localhost:5173",
        email_sender=_fake_sender,
    )
    org_repo = MongoOrganizationRepository(db)
    mem_repo = MongoMembershipRepository(db)
    invite_repo = MongoInvitationRepository(db)
    audit_repo = MongoOrgAuditRepository(db)
    lifecycle = OrganizationLifecycleService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        settings_repo=MongoOrganizationSettingsRepository(db),
        stats_repo=MongoScopedResourceStatsRepository(db),
        audit_repo=audit_repo,
    )
    svc = InvitationWorkflowService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        invite_repo=invite_repo,
        invite_pepper=_PEPPER,
        audit_repo=audit_repo,
        delivery_port=delivery,
        entitlement=TenantEntitlement(max_seats=max_seats),
    )
    t0 = _now()
    owner_a = PolicyPrincipal.from_legacy_user(user_id="u-owner-a", role="CLIENT")
    owner_b = PolicyPrincipal.from_legacy_user(user_id="u-owner-b", role="BUSINESS")
    org_a = lifecycle.create_organization(principal=owner_a, display_name="Org Alpha", org_type=OrganizationType.SMB, now=t0)
    org_b = lifecycle.create_organization(principal=owner_b, display_name="Org Beta", org_type=OrganizationType.ENTERPRISE, now=t0)
    return svc, lifecycle, org_a.organization.organization_id, org_b.organization.organization_id, owner_a, owner_b, dispatched, invite_repo


def test_same_email_multi_org_invites_hashed_storage_and_delivery_fragment(isolated_mongo_db) -> None:
    svc, _, org_a, org_b, owner_a, owner_b, dispatched, _ = _setup(isolated_mongo_db)
    t0 = _now()

    res_a = svc.issue_invitation(
        principal=owner_a,
        organization_id=org_a,
        invited_email="Multi.Tenant@IWS.LK",
        role=MemberRole.MEMBER,
        invited_by_name="Owner Alpha",
        now=t0,
    )
    res_b = svc.issue_invitation(
        principal=owner_b,
        organization_id=org_b,
        invited_email="multi.tenant@iws.lk",
        role=MemberRole.ADMIN,
        invited_by_name="Owner Beta",
        now=t0,
    )
    assert res_a.delivered is True and res_b.delivered is True
    assert "#token=" in dispatched[0]["body"]
    assert "?token=" not in dispatched[0]["body"]

    # Plaintext token never stored in Mongo
    stored = isolated_mongo_db["organization_invitations"].find_one({"invite_id": res_a.invitation.invite_id})
    assert stored is not None
    assert stored["token_hash"] != res_a.raw_token

    # Shared email user lists pending invites across both tenants cleanly
    inbox = svc.list_my_pending_invitations(actor_email="multi.tenant@iws.lk")
    assert inbox.total == 2

    # Wrong user email rejected fail-closed
    with pytest.raises(AuthorizationError):
        svc.accept_invitation(
            actor_user_id="u-wrong",
            actor_email="wrong@iws.lk",
            raw_token=res_a.raw_token,
            now=t0 + timedelta(minutes=5),
        )

    # Accept Org A + Reject Org B
    accepted = svc.accept_invitation(
        actor_user_id="u-multi",
        actor_email="multi.tenant@iws.lk",
        raw_token=res_a.raw_token,
        now=t0 + timedelta(minutes=6),
    )
    assert accepted.membership.organization_id == org_a
    assert accepted.membership.role == MemberRole.MEMBER

    rejected = svc.reject_invitation(
        actor_user_id="u-multi",
        actor_email="multi.tenant@iws.lk",
        organization_id=org_b,
        invite_id=res_b.invitation.invite_id,
        now=t0 + timedelta(minutes=7),
    )
    assert rejected.status == InvitationStatus.REJECTED


def test_resend_limits_seat_cap_and_simultaneous_accept_concurrency(isolated_mongo_db) -> None:
    svc, lifecycle, org_a, _, owner_a, _, _, _ = _setup(isolated_mongo_db, max_seats=2)
    t0 = _now()

    issued = svc.issue_invitation(
        principal=owner_a,
        organization_id=org_a,
        invited_email="race.user@iws.lk",
        role=MemberRole.VIEWER,
        now=t0,
    )
    # Max seats = 2 (1 owner + 1 pending) blocks a second invite
    with pytest.raises(DomainRuleError) as seat_err:
        svc.issue_invitation(
            principal=owner_a,
            organization_id=org_a,
            invited_email="extra.user@iws.lk",
            role=MemberRole.VIEWER,
            now=t0,
        )
    assert seat_err.value.code == "seat_limit_reached"

    # Resend inside cooldown raises RateLimitError; after cooldown rotates token hash
    with pytest.raises(RateLimitError):
        svc.resend_invitation(
            principal=owner_a,
            organization_id=org_a,
            invite_id=issued.invitation.invite_id,
            now=t0 + timedelta(seconds=15),
        )
    resent = svc.resend_invitation(
        principal=owner_a,
        organization_id=org_a,
        invite_id=issued.invitation.invite_id,
        now=t0 + timedelta(minutes=5),
    )
    assert resent.raw_token != issued.raw_token

    # Simultaneous accept permits only one winner
    def _accept(_i: int) -> str:
        try:
            svc.accept_invitation(
                actor_user_id="u-race",
                actor_email="race.user@iws.lk",
                raw_token=resent.raw_token,
                now=t0 + timedelta(minutes=6),
            )
            return "won"
        except (ConflictError, DomainRuleError, Exception):  # noqa: BLE001
            return "lost"

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(_accept, range(3)))
    assert outcomes.count("won") == 1
    assert outcomes.count("lost") == 2

    # Revoke test on a fresh org where seats remain open
    org_c = lifecycle.create_organization(principal=owner_a, display_name="Org Gamma", now=t0)
    rev_target = svc.issue_invitation(
        principal=owner_a,
        organization_id=org_c.organization.organization_id,
        invited_email="revoke@iws.lk",
        now=t0,
    )
    assert isinstance(rev_target.invitation, OrganizationInviteEntity)
    revoked = svc.revoke_invitation(
        principal=owner_a,
        organization_id=org_c.organization.organization_id,
        invite_id=rev_target.invitation.invite_id,
        now=t0 + timedelta(minutes=2),
    )
    assert revoked.status == InvitationStatus.REVOKED
