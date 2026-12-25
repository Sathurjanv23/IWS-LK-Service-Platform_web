"""Security regression tests enforcing recent interactive auth on factor removal."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.security import security_alerts
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient()["iws_recent_auth_test"]
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "recent-auth-secret-key-at-least-64-characters-long-for-testing",
            "OTP_PEPPER": "recent-auth-otp-pepper-value-for-testing",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
        }
    )

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    uid = ObjectId()
    uid_str = str(uid)
    pw = "RecentAuthStrong!2026"
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kavindu",
            "last_name": "Bandara",
            "email": "recent-auth@iws.lk",
            "normalized_email": "recent-auth@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
            "google_id": "google-sub-recent-1",
            "external_identities": [{"provider": "google", "provider_subject": "google-sub-recent-1"}],
        }
    )
    MongoPasskeyRepository(db).create_credential(
        PasskeyCredentialEntity(
            credential_id="cred-recent-1",
            user_id=uid_str,
            public_key_b64="cHVibGljLWtleQ",
            sign_count=0,
            device_name="Laptop Passkey",
            created_at=datetime.now(timezone.utc),
        )
    )
    return db, cfg, TestClient(create_app(custom_settings=cfg)), uid_str, pw


def test_stale_session_cannot_remove_passkey_or_unlink_oauth_even_after_refresh(monkeypatch):
    db, cfg, client, uid, pw = _build_env(monkeypatch)
    login = client.post("/auth/login", json={"email": "recent-auth@iws.lk", "password": pw})
    assert login.status_code == 200
    session_id = login.json()["session_id"]

    # Backdate original login created_at beyond the 15-minute recent-auth threshold
    stale_login_ts = (datetime.now(timezone.utc) - timedelta(minutes=25)).replace(tzinfo=None)
    db["auth_sessions"].update_one(
        {"session_id": session_id},
        {"$set": {"created_at": stale_login_ts}},
    )

    csrf_val = client.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    # Silent token refresh issues a brand-new access token iat, yet session created_at remains stale
    refreshed = client.post(
        "/auth/refresh",
        headers={"X-CSRF-Token": csrf_val, "Origin": "http://localhost:5173"},
    )
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    new_csrf = refreshed.cookies.get(cfg.cookies.csrf_cookie_name) or csrf_val

    headers = {
        "Authorization": f"Bearer {new_access}",
        "X-CSRF-Token": new_csrf,
        "Origin": "http://localhost:5173",
    }
    del_pk = client.delete("/auth/passkeys/cred-recent-1", headers=headers)
    assert del_pk.status_code == 403
    assert "recent authentication" in del_pk.json()["detail"].lower()

    del_oauth = client.delete("/auth/oauth/links/google", headers=headers)
    assert del_oauth.status_code == 403
    assert "recent authentication" in del_oauth.json()["detail"].lower()

    # Sessionless JWT with stale iat also blocked
    stale_jwt = AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email="recent-auth@iws.lk",
        role="CLIENT",
        now=datetime.now(timezone.utc) - timedelta(minutes=20),
    )
    assert (
        client.delete(
            "/auth/passkeys/cred-recent-1",
            headers={"Authorization": f"Bearer {stale_jwt}"},
        ).status_code
        == 403
    )


def test_fresh_login_allows_passkey_and_oauth_removal(monkeypatch):
    _, cfg, client, _, pw = _build_env(monkeypatch)
    login = client.post("/auth/login", json={"email": "recent-auth@iws.lk", "password": pw})
    assert login.status_code == 200
    headers = {
        "X-CSRF-Token": client.cookies.get(cfg.cookies.csrf_cookie_name) or "",
        "Origin": "http://localhost:5173",
    }
    assert client.delete("/auth/passkeys/cred-recent-1", headers=headers).status_code == 200
    assert client.delete("/auth/oauth/links/google", headers=headers).status_code == 200
