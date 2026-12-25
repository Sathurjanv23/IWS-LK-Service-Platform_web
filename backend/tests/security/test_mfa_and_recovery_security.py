"""Security regression tests verifying suspended-account entry denial & selective session retention."""

from datetime import datetime, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.security import security_alerts
from app.infrastructure.security.jwt_service import AccessTokenService
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.recovery_codes import generate_recovery_code_set
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient()["iws_mfa_recovery_sec_test"]
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "mfa-recovery-sec-secret-key-at-least-64-chars-long-value",
            "MFA_ENCRYPTION_KEY": "mfa-recovery-sec-master-key-material-64-chars-long-value",
            "OTP_PEPPER": "mfa-recovery-sec-otp-pepper-value-for-testing",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "AUTH_RATE_LIMIT_LOGIN_IP": "200",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "200",
            "AUTH_RATE_LIMIT_MFA_USER": "200",
        }
    )

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    return db, cfg, create_app(custom_settings=cfg)


def test_suspended_account_blocked_across_mfa_magic_link_and_oauth_exchange(monkeypatch):
    db, cfg, app = _build_env(monkeypatch)
    uid = ObjectId()
    uid_str = str(uid)
    email = "suspended-guard@iws.lk"
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Ruwan",
            "last_name": "Perera",
            "email": email,
            "normalized_email": email,
            "role": "CLIENT",
            "status": "Suspended",
            "email_verified": True,
            "password": hash_password("SuspendedGuard!2026"),
            "password_scheme": "argon2id",
            "mfa_enabled": False,
        }
    )
    enc, _ = TotpService(cfg.MFA_ENCRYPTION_KEY).generate_provisioning(user_id=uid_str, email=email)
    recovery = generate_recovery_code_set(user_id=uid_str, pepper=cfg.OTP_PEPPER, count=4)
    MongoMfaRepository(db).activate_totp(
        uid_str,
        encrypted_envelope=enc,
        first_used_slot=1,
        recovery_hashes=list(recovery.digests),
        now=datetime.now(timezone.utc),
    )

    client = TestClient(app)
    tok_svc = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER)

    magic = tok_svc.issue_secret_token(purpose=AuthTokenPurpose.MAGIC_LOGIN, destination=email, ttl_minutes=5)
    assert client.post("/auth/verify-magic-link", json={"token": magic.plaintext_value}).status_code == 403

    oauth = tok_svc.issue_secret_token(
        purpose=AuthTokenPurpose.OAUTH_EXCHANGE,
        destination=email,
        user_id=uid_str,
        ttl_minutes=5,
    )
    assert client.post("/auth/oauth/exchange", json={"code": oauth.plaintext_value}).status_code == 403

    mfa_tok = AccessTokenService(cfg.auth).create_mfa_challenge_token(
        user_id=uid_str,
        email=email,
        role="CLIENT",
        amr=("pwd",),
    )
    assert (
        client.post(
            "/auth/mfa/verify",
            json={"mfa_token": mfa_tok, "code": recovery.plaintext_codes[0], "method": "recovery"},
        ).status_code
        == 403
    )


def test_change_password_keep_current_session_false_revokes_all_and_clears_cookies(monkeypatch):
    db, cfg, app = _build_env(monkeypatch)
    uid = ObjectId()
    email = "keep-false@iws.lk"
    pw = "KeepFalseInit!2026"
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Nimal",
            "last_name": "Silva",
            "email": email,
            "normalized_email": email,
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
        }
    )

    browser_a = TestClient(app)
    browser_b = TestClient(app)
    assert browser_a.post("/auth/login", json={"email": email, "password": pw}).status_code == 200
    assert browser_b.post("/auth/login", json={"email": email, "password": pw}).status_code == 200

    csrf_a = browser_a.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    res = browser_a.post(
        "/auth/change-password",
        json={
            "current_password": pw,
            "new_password": "KeepFalseNext!2026",
            "confirm_password": "KeepFalseNext!2026",
            "keep_current_session": False,
        },
        headers={"X-CSRF-Token": csrf_a, "Origin": "http://localhost:5173"},
    )
    assert res.status_code == 200
    assert res.json()["revoked_sessions"] >= 2
    assert browser_a.get("/auth/me").status_code == 401
    assert browser_b.get("/auth/me").status_code == 401
