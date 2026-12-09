"""Unit & integration tests for Task 019 opaque refresh rotation and reuse cascade."""

from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.modules.identity.session_domain import DeviceMetadata, SessionStatus
from app.modules.identity.session_service import (
    SessionLifecycleService,
    SessionPolicyConfig,
    digest_refresh_secret,
    generate_opaque_refresh_secret,
)
from app.shared.errors import AuthenticationError

_TEST_HMAC = "hmac-key-for-session-testing-minimum-32-chars"


def test_opaque_refresh_generation_and_hmac_digest_isolation():
    r1 = generate_opaque_refresh_secret()
    r2 = generate_opaque_refresh_secret()
    assert r1 != r2
    assert len(r1) >= 60

    d1 = digest_refresh_secret(r1, hmac_key=_TEST_HMAC)
    d2 = digest_refresh_secret(r1, hmac_key="another-distinct-hmac-key-for-testing-purposes")
    assert d1 != r1
    assert len(d1) == 64
    assert d1 != d2


def test_session_lifecycle_service_single_use_rotation_grace_and_reuse_detection():
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    repo = MongoSessionRepository(db)
    svc = SessionLifecycleService(
        sessions=repo,
        config=SessionPolicyConfig(hmac_key=_TEST_HMAC, refresh_ttl_days=14, grace_seconds=10),
    )

    t0 = datetime(2026, 12, 9, 17, 15, tzinfo=timezone.utc)
    issued = svc.issue_session(
        user_id="user-77",
        device=DeviceMetadata.from_request(user_agent="Edge Windows", ip_address="192.0.2.44"),
        now=t0,
    )
    # Plaintext refresh value is never stored in MongoDB
    raw_doc = db["auth_sessions"].find_one({"session_id": issued.session.session_id})
    assert raw_doc is not None
    assert issued.raw_refresh_value not in str(raw_doc)

    # Normal rotation produces brand-new plaintext refresh value
    rotated = svc.rotate_session(issued.raw_refresh_value, now=t0 + timedelta(seconds=3))
    assert rotated.grace_replay is False
    assert rotated.new_refresh_value is not None
    assert rotated.new_refresh_value != issued.raw_refresh_value

    # First duplicate in-flight retry within grace window succeeds once
    grace = svc.rotate_session(issued.raw_refresh_value, now=t0 + timedelta(seconds=6))
    assert grace.grace_replay is True
    assert grace.new_refresh_value is None

    # Replay after grace claim compromises family so even latest rotated token is rejected
    with pytest.raises(AuthenticationError, match="reuse detected"):
        svc.rotate_session(issued.raw_refresh_value, now=t0 + timedelta(seconds=7))

    compromised = repo.get_by_id(issued.session.session_id)
    assert compromised is not None and compromised.status == SessionStatus.COMPROMISED

    with pytest.raises(AuthenticationError):
        svc.rotate_session(rotated.new_refresh_value, now=t0 + timedelta(seconds=8))
