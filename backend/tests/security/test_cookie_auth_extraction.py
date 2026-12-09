"""Security regression tests for Bearer + HttpOnly cookie JWT extraction."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.config import settings
from app.core.settings import build_settings
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_user(monkeypatch, *, revoked_sid: str | None = None):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one({
        "_id": uid,
        "email": "cookie-user@iws.lk",
        "first_name": "Cookie",
        "last_name": "Tester",
        "role": "CLIENT",
        "status": "Active",
    })
    if revoked_sid is not None:
        now = datetime.now(timezone.utc)
        db["auth_sessions"].insert_one({
            "session_id": revoked_sid,
            "user_id": str(uid),
            "status": "revoked",
            "created_at": now - timedelta(minutes=5),
            "expires_at": now + timedelta(days=7),
        })
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    return str(uid)


def test_cookie_access_token_authenticates_user_profile(monkeypatch):
    uid = _seed_user(monkeypatch)
    token = auth_utils.create_access_token(uid, "cookie-user@iws.lk", "CLIENT")
    client = TestClient(app)
    client.cookies.set(settings.cookies.access_cookie_name, token)

    res = client.get("/user/profile")
    assert res.status_code == 200
    assert res.json()["email"] == "cookie-user@iws.lk"


def test_malformed_authorization_header_does_not_fallback_to_cookie(monkeypatch):
    uid = _seed_user(monkeypatch)
    token = auth_utils.create_access_token(uid, "cookie-user@iws.lk", "CLIENT")
    client = TestClient(app)
    client.cookies.set(settings.cookies.access_cookie_name, token)

    res = client.get("/user/profile", headers={"Authorization": "Basic dXNlcjpwYXNz"})
    assert res.status_code == 401


def test_mfa_challenge_token_in_access_cookie_and_revoked_session_rejected(monkeypatch):
    uid = _seed_user(monkeypatch, revoked_sid="sess-revoked-023")
    client = TestClient(app)

    mfa_token = AccessTokenService(settings.auth).create_token(
        uid,
        "cookie-user@iws.lk",
        "CLIENT",
        token_use=TokenUse.MFA_CHALLENGE,
    )
    client.cookies.set(settings.cookies.access_cookie_name, mfa_token)
    assert client.get("/user/profile").status_code == 401

    revoked_access = auth_utils.create_access_token(
        uid, "cookie-user@iws.lk", "CLIENT", session_id="sess-revoked-023"
    )
    client.cookies.set(settings.cookies.access_cookie_name, revoked_access)
    assert client.get("/user/profile").status_code == 401


def test_isolated_app_respects_custom_access_cookie_name_and_missing_creds(monkeypatch):
    uid = _seed_user(monkeypatch)
    custom_cfg = build_settings({
        "APP_ENV": "testing",
        "SECRET_KEY": "k" * 64,
        "COOKIE_ACCESS_NAME": "custom_iws_access",
    })
    isolated = create_app(custom_settings=custom_cfg, init_db_on_startup=False)
    token = AccessTokenService(custom_cfg.auth).create_access_token(
        uid, "cookie-user@iws.lk", "CLIENT"
    )
    client = TestClient(isolated)
    assert client.get("/user/profile").status_code == 401

    client.cookies.set("custom_iws_access", token)
    res = client.get("/user/profile")
    assert res.status_code == 200
    assert res.json()["email"] == "cookie-user@iws.lk"
