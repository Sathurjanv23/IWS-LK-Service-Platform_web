"""Unit tests for organization invitations, HMAC token hashing, resend limits, and state transitions."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.invitations import (
    InvitationStatus,
    OrganizationInviteEntity,
    ensure_no_duplicate_pending_invite,
    generate_invite_token,
    hash_invite_token,
)
from app.modules.organizations.membership import MemberRole
from app.shared.errors import (
    AuthorizationError,
    DomainRuleError,
    DuplicateResourceError,
    InvalidStateTransitionError,
    RateLimitError,
    ValidationError,
)

_TEST_PEPPER = "test-invite-pepper-key-at-least-32-chars"


def _now() -> datetime:
    return datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)


def _org(status: OrganizationStatus = OrganizationStatus.ACTIVE, org_id: str = "org-1") -> OrganizationEntity:
    ts = _now()
    return OrganizationEntity(
        organization_id=org_id,
        slug="lanka-ops" if org_id == "org-1" else "kandy-ops",
        display_name="Lanka Ops",
        legal_name="Lanka Ops (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=status,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=ts,
        updated_at=ts,
    )


def _invite(*, org_id: str = "org-1", email: str = "New.Member@IWS.LK", ttl_hours: int = 72) -> tuple[OrganizationInviteEntity, str]:
    raw = generate_invite_token()
    digest = hash_invite_token(raw_token=raw, pepper=_TEST_PEPPER)
    ts = _now()
    entity = OrganizationInviteEntity(
        invite_id="inv-1",
        organization_id=org_id,
        invited_email=email,
        role=MemberRole.MEMBER,
        token_hash=digest,
        status=InvitationStatus.PENDING,
        invited_by_user_id="u-owner",
        created_at=ts,
        expires_at=ts + timedelta(hours=ttl_hours),
        updated_at=ts,
        last_sent_at=ts,
        max_resends=2,
    )
    return entity, raw


def test_token_generation_hmac_digest_and_owner_role_prohibition():
    raw1 = generate_invite_token()
    raw2 = generate_invite_token()
    assert raw1 != raw2
    assert len(raw1) >= 32
    d1 = hash_invite_token(raw_token=raw1, pepper=_TEST_PEPPER)
    d2 = hash_invite_token(raw_token=raw1, pepper=_TEST_PEPPER)
    assert d1 == d2
    assert len(d1) == 64

    with pytest.raises(ValidationError):
        generate_invite_token(num_bytes=12)

    with pytest.raises(DomainRuleError) as owner_err:
        OrganizationInviteEntity(
            invite_id="inv-owner",
            organization_id="org-1",
            invited_email="user@iws.lk",
            role=MemberRole.OWNER,
            token_hash=d1,
            status=InvitationStatus.PENDING,
            invited_by_user_id="u-owner",
            created_at=_now(),
            expires_at=_now() + timedelta(hours=24),
            updated_at=_now(),
            last_sent_at=_now(),
        )
    assert owner_err.value.code == "invite_owner_forbidden"


def test_resend_limits_cooldown_and_duplicate_checks():
    invite, _ = _invite()
    t0 = _now()

    # Duplicate check catches same normalized email in same org, but allows different org
    ensure_no_duplicate_pending_invite([invite], organization_id="org-2", invited_email="new.member@iws.lk", now=t0)
    with pytest.raises(DuplicateResourceError):
        ensure_no_duplicate_pending_invite([invite], organization_id="org-1", invited_email="  NEW.MEMBER@iws.lk ", now=t0)

    # Cooldown enforced
    new_hash = hash_invite_token(raw_token=generate_invite_token(), pepper=_TEST_PEPPER)
    with pytest.raises(RateLimitError) as cd_err:
        invite.resend(new_token_hash=new_hash, now=t0 + timedelta(seconds=10), cooldown_seconds=60)
    assert cd_err.value.code == "invite_resend_cooldown"

    resent1 = invite.resend(new_token_hash=new_hash, now=t0 + timedelta(seconds=120), cooldown_seconds=60)
    assert resent1.resend_count == 1
    assert resent1.token_hash == new_hash

    new_hash2 = hash_invite_token(raw_token=generate_invite_token(), pepper=_TEST_PEPPER)
    resent2 = resent1.resend(new_token_hash=new_hash2, now=t0 + timedelta(seconds=300), cooldown_seconds=60)
    assert resent2.resend_count == 2

    with pytest.raises(RateLimitError) as max_err:
        resent2.resend(new_token_hash=new_hash2, now=t0 + timedelta(seconds=500), cooldown_seconds=60)
    assert max_err.value.code == "invite_resend_limit_exceeded"


def test_accept_reject_revoke_expiry_and_recipient_isolation():
    org = _org()
    t0 = _now()
    invite, _ = _invite(ttl_hours=24)

    # Wrong recipient fails closed
    with pytest.raises(AuthorizationError) as mismatch:
        invite.accept(actor_user_id="u-stranger", actor_email="stranger@iws.lk", now=t0 + timedelta(hours=1), organization=org)
    assert mismatch.value.code == "invite_recipient_mismatch"

    # Expired invitation fails cleanly
    with pytest.raises(DomainRuleError) as exp_err:
        invite.accept(actor_user_id="u-new", actor_email="new.member@iws.lk", now=t0 + timedelta(hours=25), organization=org)
    assert exp_err.value.code == "invite_expired"

    # Accept succeeds cleanly and blocks replay
    accepted = invite.accept(actor_user_id="u-new", actor_email="new.member@iws.lk", now=t0 + timedelta(hours=2), organization=org)
    assert accepted.status == InvitationStatus.ACCEPTED
    with pytest.raises(InvalidStateTransitionError):
        accepted.accept(actor_user_id="u-new", actor_email="new.member@iws.lk", now=t0 + timedelta(hours=3), organization=org)
    with pytest.raises(InvalidStateTransitionError):
        accepted.revoke(actor_user_id="u-owner", now=t0 + timedelta(hours=3), organization=org)

    # Reject and revoke branches
    invite2, _ = _invite()
    rejected = invite2.reject(actor_email="new.member@iws.lk", now=t0 + timedelta(hours=1))
    assert rejected.status == InvitationStatus.REJECTED

    invite3, _ = _invite()
    revoked = invite3.revoke(actor_user_id="u-owner", now=t0 + timedelta(hours=1), organization=org)
    assert revoked.status == InvitationStatus.REVOKED
