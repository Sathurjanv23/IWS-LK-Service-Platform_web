"""Security regression tests for Task 012 hardened JWT verification dependency."""

from datetime import datetime, timedelta, timezone

import jwt
import mongomock
from app.config import settings
from app.core.settings import build_settings
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_user(monkeypatch, *, status: str = "Active", tokens_valid_after=None):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    doc = {
        "_id": uid,
        "email": "member@iws.lk",
        "role": "CLIENT",
        "status": status,
    }
    if tokens_valid_after is not None:
        doc["tokens_valid_after"] = tokens_valid_after
    db["users"].insert_one(doc)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    return str(uid)


def test_get_current_user_rejects_mfa_challenge_wrong_issuer_and_audience(monkeypatch):
    uid = _seed_user(monkeypatch)
    client = TestClient(app)

    challenge_token = AccessTokenService(settings.auth).create_token(
        uid,
        "member@iws.lk",
        "CLIENT",
        token_use=TokenUse.MFA_CHALLENGE,
    )
    assert (
        client.get(
            "/user/profile",
            headers={"Authorization": f"Bearer {challenge_token}"},
        ).status_code
        == 401
    )

    now = datetime.now(timezone.utc).replace(microsecond=0)
    wrong_aud = jwt.encode(
        {
            "sub": uid,
            "email": "member@iws.lk",
            "role": "CLIENT",
            "iss": settings.JWT_ISSUER,
            "aud": "other-service",
            "jti": "j-aud",
            "token_use": "access",
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=10),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
        headers={"kid": settings.JWT_KEY_ID},
    )
    assert (
        client.get(
            "/user/profile",
            headers={"Authorization": f"Bearer {wrong_aud}"},
        ).status_code
        == 401
    )

    wrong_iss = jwt.encode(
        {
            "sub": uid,
            "email": "member@iws.lk",
            "role": "CLIENT",
            "iss": "evil.example",
            "aud": settings.JWT_AUDIENCE,
            "jti": "j-iss",
            "token_use": "access",
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=10),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
        headers={"kid": settings.JWT_KEY_ID},
    )
    assert (
        client.get(
            "/user/profile",
            headers={"Authorization": f"Bearer {wrong_iss}"},
        ).status_code
        == 401
    )


def test_get_current_user_blocks_disabled_and_invalidated_tokens_and_allows_rotation(monkeypatch):
    disabled_uid = _seed_user(monkeypatch, status="Disabled")
    client = TestClient(app)
    disabled_token = auth_utils.create_access_token(disabled_uid, "member@iws.lk", "CLIENT")
    assert (
        client.get(
            "/user/profile",
            headers={"Authorization": f"Bearer {disabled_token}"},
        ).status_code
        == 403
    )

    # Token issued before tokens_valid_after watermark is rejected with 401
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid = _seed_user(monkeypatch, status="Active", tokens_valid_after=now + timedelta(seconds=30))
    old_token = AccessTokenService(settings.auth).create_access_token(
        uid,
        "member@iws.lk",
        "CLIENT",
        now=now,
    )
    assert (
        client.get(
            "/user/profile",
            headers={"Authorization": f"Bearer {old_token}"},
        ).status_code
        == 401
    )

    # Previous signing key succeeds cleanly during rotation window
    prev_key = "p" * 64
    curr_key = "c" * 64
    old_cfg = build_settings({"APP_ENV": "testing", "SECRET_KEY": prev_key, "JWT_KEY_ID": "v1"})
    rotated_cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": curr_key,
            "JWT_KEY_ID": "v2",
            "JWT_PREVIOUS_SECRET_KEY": prev_key,
            "JWT_PREVIOUS_KEY_ID": "v1",
        }
    )
    rotated_token = AccessTokenService(old_cfg.auth).create_access_token(
        uid, "member@iws.lk", "CLIENT", now=now
    )
    monkeypatch.setattr(auth_utils, "settings", rotated_cfg)
    monkeypatch.setattr(auth_utils.users_collection, "find_one", lambda q: {"_id": ObjectId(uid), "email": "member@iws.lk", "role": "CLIENT", "status": "Active"})
    res = client.get("/user/profile", headers={"Authorization": f"Bearer {rotated_token}"})
    assert res.status_code == 200
