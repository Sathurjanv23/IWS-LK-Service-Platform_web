"""Integration tests for Task 020 session revocation policies and auth invalidation."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.config import settings
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.identity.domain import AccountStatus
from app.modules.identity.session_domain import (
    DeviceMetadata,
    SessionRevocationReason,
)
from app.modules.identity.session_service import (
    SessionLifecycleService,
    SessionPolicyConfig,
    SessionRevocationService,
)
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def test_revocation_policies_single_bulk_credential_change_and_lock(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    user_repo = MongoUserRepository(db)
    session_repo = MongoSessionRepository(db)

    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "email": "multi@iws.lk",
            "normalized_email": "multi@iws.lk",
            "role": "CLIENT",
            "status": AccountStatus.ACTIVE.value,
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])

    lifecycle = SessionLifecycleService(
        sessions=session_repo,
        config=SessionPolicyConfig(hmac_key="hmac-key-for-revocation-policy-tests-32b"),
    )
    revoker = SessionRevocationService(sessions=session_repo, identity_security=user_repo)

    now = datetime.now(timezone.utc) - timedelta(seconds=20)
    s1 = lifecycle.issue_session(
        user_id=str(uid),
        device=DeviceMetadata.from_request(user_agent="Chrome", ip_address="10.0.0.1"),
        now=now,
    )
    s2 = lifecycle.issue_session(
        user_id=str(uid),
        device=DeviceMetadata.from_request(user_agent="Firefox", ip_address="10.0.0.2"),
        now=now,
    )
    lifecycle.issue_session(
        user_id=str(uid),
        device=DeviceMetadata.from_request(user_agent="Edge", ip_address="10.0.0.3"),
        now=now,
    )

    tok1 = AccessTokenService(settings.auth).create_access_token(
        str(uid), "multi@iws.lk", "CLIENT", session_id=s1.session.session_id, now=now
    )
    tok2 = AccessTokenService(settings.auth).create_access_token(
        str(uid), "multi@iws.lk", "CLIENT", session_id=s2.session.session_id, now=now
    )
    legacy_no_sid = AccessTokenService(settings.auth).create_access_token(
        str(uid), "multi@iws.lk", "CLIENT", now=now - timedelta(seconds=5)
    )

    client = TestClient(app)
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok1}"}).status_code == 200
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok2}"}).status_code == 200

    # Revoking single session blocks s1 access token immediately while keeping s2 active
    assert revoker.revoke_single_session(session_id=s1.session.session_id, user_id=str(uid), now=now)
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok1}"}).status_code == 401
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok2}"}).status_code == 200

    # Revoking other sessions preserves current s2 and terminates s3
    assert revoker.revoke_other_sessions(
        user_id=str(uid), current_session_id=s2.session.session_id, now=now
    ) == 1
    assert [s.session_id for s in session_repo.list_active_for_user(str(uid), now=now)] == [
        s2.session.session_id
    ]

    # Credential reset revokes remaining sessions & invalidates even legacy non-sid JWTs via watermark
    reset_at = now + timedelta(seconds=10)
    revoker.revoke_on_credential_change(
        user_id=str(uid),
        reason=SessionRevocationReason.CREDENTIAL_RESET,
        now=reset_at,
    )
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {legacy_no_sid}"}).status_code == 401
    assert session_repo.list_active_for_user(str(uid), now=reset_at) == []

    # Account lock revokes newly issued session cleanly
    s4 = lifecycle.issue_session(
        user_id=str(uid),
        device=DeviceMetadata.from_request(user_agent="Chrome", ip_address="10.0.0.4"),
        now=reset_at,
    )
    tok4 = AccessTokenService(settings.auth).create_access_token(
        str(uid), "multi@iws.lk", "CLIENT", session_id=s4.session.session_id, now=reset_at
    )
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok4}"}).status_code == 200

    assert revoker.revoke_on_account_lock(
        user_id=str(uid), target_status=AccountStatus.DISABLED, now=reset_at + timedelta(seconds=2)
    ) == 1
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {tok4}"}).status_code == 401
