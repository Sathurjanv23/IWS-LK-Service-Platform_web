"""Integration tests for Task 018 MongoSessionRepository atomic rotation and revocation."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.modules.identity.session_domain import (
    DeviceMetadata,
    SessionEntity,
    SessionRevocationReason,
    SessionStatus,
)
from app.modules.identity.session_repositories import (
    RotationOutcome,
    SessionRepository,
)


def _make_repo() -> MongoSessionRepository:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    return MongoSessionRepository(db)


def test_mongo_session_repository_protocol_rotation_grace_and_reuse_cascade():
    repo = _make_repo()
    assert isinstance(repo, SessionRepository)

    t0 = datetime(2026, 12, 9, 16, 30, tzinfo=timezone.utc)
    sess = SessionEntity(
        session_id="sess-a",
        user_id="user-1",
        token_family_id="fam-alpha",
        refresh_token_digest="dig-1",
        created_at=t0,
        expires_at=t0 + timedelta(days=14),
        last_seen_at=t0,
        device=DeviceMetadata.from_request(user_agent="Chrome Windows", ip_address="198.51.100.7"),
    )
    created = repo.create_session(sess)
    assert created.session_id == "sess-a"

    # Normal rotation dig-1 -> dig-2
    res1 = repo.rotate_refresh_token(
        presented_digest="dig-1",
        new_digest="dig-2",
        new_expires_at=t0 + timedelta(days=14, seconds=5),
        now=t0 + timedelta(seconds=5),
        grace_seconds=10,
    )
    assert res1.outcome == RotationOutcome.ROTATED
    assert res1.session is not None and res1.session.rotation_generation == 2

    # First concurrent retry inside 10s grace window allowed as GRACE_REPLAY
    res_grace = repo.rotate_refresh_token(
        presented_digest="dig-1",
        new_digest="dig-ignored",
        new_expires_at=t0 + timedelta(days=14),
        now=t0 + timedelta(seconds=8),
        grace_seconds=10,
    )
    assert res_grace.outcome == RotationOutcome.GRACE_REPLAY

    # Second replay of dig-1 triggers REUSE_DETECTED and compromises entire family
    res_reuse = repo.rotate_refresh_token(
        presented_digest="dig-1",
        new_digest="dig-ignored-2",
        new_expires_at=t0 + timedelta(days=14),
        now=t0 + timedelta(seconds=9),
        grace_seconds=10,
    )
    assert res_reuse.outcome == RotationOutcome.REUSE_DETECTED
    assert res_reuse.family_id == "fam-alpha"

    compromised = repo.get_by_id("sess-a")
    assert compromised is not None
    assert compromised.status == SessionStatus.COMPROMISED
    assert compromised.revocation_reason == SessionRevocationReason.REUSE_DETECTED.value


def test_mongo_session_repository_listing_touch_and_selective_revocation():
    repo = _make_repo()
    t0 = datetime(2026, 12, 9, 17, 0, tzinfo=timezone.utc)
    for idx in (1, 2, 3):
        repo.create_session(
            SessionEntity(
                session_id=f"s-{idx}",
                user_id="user-42",
                token_family_id=f"fam-{idx}",
                refresh_token_digest=f"digest-{idx}",
                created_at=t0,
                expires_at=t0 + timedelta(days=14),
                last_seen_at=t0 + timedelta(minutes=idx),
            )
        )

    assert len(repo.list_active_for_user("user-42", now=t0 + timedelta(minutes=5))) == 3
    assert repo.touch_activity("s-1", now=t0 + timedelta(minutes=10)) is True

    # Remote revoke scopes by user_id (wrong user_id cannot revoke)
    assert (
        repo.revoke_session(
            "s-2",
            user_id="attacker",
            now=t0 + timedelta(minutes=11),
            reason=SessionRevocationReason.REMOTE_REVOKE,
        )
        is False
    )
    assert (
        repo.revoke_session(
            "s-2",
            user_id="user-42",
            now=t0 + timedelta(minutes=11),
            reason=SessionRevocationReason.REMOTE_REVOKE,
        )
        is True
    )

    # Revoke all others except current s-1
    revoked_count = repo.revoke_all_for_user(
        "user-42",
        now=t0 + timedelta(minutes=12),
        reason=SessionRevocationReason.LOGOUT_ALL,
        except_session_id="s-1",
    )
    assert revoked_count == 1
    active = repo.list_active_for_user("user-42", now=t0 + timedelta(minutes=12))
    assert [s.session_id for s in active] == ["s-1"]
