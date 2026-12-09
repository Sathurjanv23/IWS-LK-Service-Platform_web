"""Unit and contract tests for Task 017 session domain entities and protocols."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.identity.session_domain import (
    DeviceMetadata,
    SessionEntity,
    SessionRevocationReason,
    SessionStatus,
)
from app.modules.identity.session_repositories import (
    RefreshRotationResult,
    RotationOutcome,
    SessionRepository,
)
from app.shared.errors import ValidationError


def test_device_metadata_minimizes_ip_and_summarizes_user_agent():
    meta = DeviceMetadata.from_request(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0.0.0 Safari/537.36",
        ip_address="203.94.12.88",
    )
    assert meta.device_label == "Chrome on Windows"
    assert meta.ip_prefix == "203.94.12.0/24"
    assert "88" not in meta.ip_prefix

    ipv6 = DeviceMetadata.from_request(
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0) Safari/604.1",
        ip_address="2001:0db8:85a3:0000:0000:8a2e:0370:7334",
    )
    assert ipv6.device_label == "Safari on iOS"
    assert ipv6.ip_prefix.endswith("::/48")


def test_session_entity_rotation_grace_window_and_revocation():
    now = datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)
    sess = SessionEntity(
        session_id="sess-1",
        user_id="user-1",
        token_family_id="fam-1",
        refresh_token_digest="digest-1",
        created_at=now,
        expires_at=now + timedelta(days=14),
        last_seen_at=now,
        device=DeviceMetadata.from_request(user_agent="Firefox Linux", ip_address="10.0.1.5"),
    )
    assert sess.is_active(now) is True
    assert sess.matches_current_digest("digest-1") is True

    # Rotate digest-1 -> digest-2 with 10s concurrency grace window
    sess.rotate(
        new_digest="digest-2",
        new_expires_at=now + timedelta(days=14, seconds=5),
        now=now + timedelta(seconds=5),
        grace_seconds=10,
    )
    assert sess.rotation_generation == 2
    assert sess.matches_current_digest("digest-2") is True
    assert sess.matches_previous_within_grace("digest-1", now + timedelta(seconds=10)) is True
    assert sess.matches_previous_within_grace("digest-1", now + timedelta(seconds=20)) is False

    sess.mark_revoked(reason=SessionRevocationReason.REUSE_DETECTED, now=now + timedelta(seconds=21))
    assert sess.status == SessionStatus.COMPROMISED
    assert sess.is_active(now + timedelta(seconds=21)) is False
    with pytest.raises(ValidationError):
        sess.rotate(
            new_digest="digest-3",
            new_expires_at=now + timedelta(days=14),
            now=now + timedelta(seconds=22),
        )


def test_session_repository_protocol_contract_is_runtime_checkable():
    class _StubRepo:
        def create_session(self, session): return session
        def get_by_id(self, session_id): return None
        def get_by_refresh_digest(self, digest): return None
        def list_active_for_user(self, user_id, *, now): return []
        def rotate_refresh_token(self, *, presented_digest, new_digest, new_expires_at, now, grace_seconds=10):
            return RefreshRotationResult(outcome=RotationOutcome.NOT_FOUND)
        def touch_activity(self, session_id, *, now): return False
        def revoke_session(self, session_id, *, user_id=None, now, reason): return False
        def revoke_family(self, token_family_id, *, now, reason): return 0
        def revoke_all_for_user(self, user_id, *, now, reason, except_session_id=None): return 0

    assert isinstance(_StubRepo(), SessionRepository)
