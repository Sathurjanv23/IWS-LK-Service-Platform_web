"""Integration tests for Task 050 secure password reset, session revocation & MFA preservation."""

import re
from datetime import datetime, timedelta, timezone

import mongomock
import pyotp
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.infrastructure.security.totp_service import TotpService
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "secure-reset-test-pepper-value-1234",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "AUTH_RATE_LIMIT_RECOVERY_TARGET": "20",
            "AUTH_RATE_LIMIT_LOGIN_IP": "50",
            "AUTH_RATE_LIMIT_MFA_USER": "50",
        }
    )


@pytest.fixture
def reset_security_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_secure_reset_test"]
    cfg = _build_settings()
    sent_emails = []

    def _capture_send(to_email: str, subject: str, body: str, raise_on_error: bool = False):
        sent_emails.append({"to": to_email, "subject": subject, "body": body})
        return True

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_routes, "send_email", _capture_send)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    return db, cfg, create_app(custom_settings=cfg), sent_emails


def test_reset_password_revokes_all_sessions_enforces_no_autologin_and_clears_lockout(reset_security_env):
    db, cfg, app, sent_emails = reset_security_env
    old_pw = "OldPassword!2026"
    new_pw = "BrandNewStrongPass!2026"
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Ruwan",
            "last_name": "Perera",
            "email": "ruwan-reset@iws.lk",
            "normalized_email": "ruwan-reset@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(old_pw),
            "password_scheme": "argon2id",
        }
    )

    device_a = TestClient(app)
    device_b = TestClient(app)

    login_a = device_a.post("/auth/login", json={"email": "ruwan-reset@iws.lk", "password": old_pw})
    login_b = device_b.post("/auth/login", json={"email": "ruwan-reset@iws.lk", "password": old_pw})
    assert login_a.status_code == 200
    assert login_b.status_code == 200
    bearer_a = login_a.json()["access_token"]
    assert device_a.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {bearer_a}"}).status_code == 200

    # Simulate lockout prior to recovery
    db["users"].update_one(
        {"_id": uid},
        {"$set": {"failed_login_attempts": 5, "locked_until": datetime.now(timezone.utc) + timedelta(minutes=15)}},
    )

    assert device_a.post("/auth/forgot-password", json={"email": "ruwan-reset@iws.lk"}).status_code == 200
    match = re.search(r"token=([A-Za-z0-9\-_]+)", sent_emails[-1]["body"])
    assert match is not None
    reset_token = match.group(1)

    reset_res = device_a.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "password": new_pw, "confirm_password": new_pw},
    )
    assert reset_res.status_code == 200
    body = reset_res.json()
    assert body["message"].startswith("Password reset successfully")
    # No auto-login bypass: never return tokens/sessions or set active session cookies.
    assert "access_token" not in body
    assert "token" not in body
    assert "session_id" not in body
    assert not reset_res.cookies.get(cfg.cookies.access_cookie_name)
    assert not reset_res.cookies.get(cfg.cookies.refresh_cookie_name)

    # Single-use token cannot be replayed.
    replay = device_a.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "password": new_pw, "confirm_password": new_pw},
    )
    assert replay.status_code == 400

    # All prior sessions, Bearer access tokens, and refresh cookies must be revoked immediately.
    assert device_a.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {bearer_a}"}).status_code == 401
    assert device_b.get("/api/v1/auth/sessions").status_code == 401
    assert (
        device_b.post(
            "/api/v1/auth/refresh",
            headers={
                "X-CSRF-Token": device_b.cookies.get(cfg.cookies.csrf_cookie_name) or "",
                "Origin": "http://localhost:5173",
            },
        ).status_code
        == 401
    )

    updated_user = db["users"].find_one({"_id": uid})
    assert updated_user is not None
    assert updated_user["password_scheme"] == "argon2id"
    assert updated_user.get("tokens_valid_after") is not None
    assert updated_user.get("failed_login_attempts", 0) == 0
    assert updated_user.get("locked_until") is None

    # Old password fails; new password works cleanly.
    assert device_a.post("/auth/login", json={"email": "ruwan-reset@iws.lk", "password": old_pw}).status_code == 401
    new_login = device_a.post("/auth/login", json={"email": "ruwan-reset@iws.lk", "password": new_pw})
    assert new_login.status_code == 200
    assert new_login.json().get("access_token")


def test_reset_password_preserves_mfa_enforcement(reset_security_env):
    db, cfg, app, sent_emails = reset_security_env
    old_pw = "MfaOldResetPass!2026"
    new_pw = "MfaNewResetPass!2026"
    uid = ObjectId()
    user_id = str(uid)
    envelope, bundle = TotpService(cfg.MFA_ENCRYPTION_KEY).generate_provisioning(
        user_id=user_id,
        email="mfa-reset@iws.lk",
    )
    raw_secret = bundle.manual_entry
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Amali",
            "last_name": "Jayawardena",
            "email": "mfa-reset@iws.lk",
            "normalized_email": "mfa-reset@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(old_pw),
            "password_scheme": "argon2id",
            "mfa_enabled": True,
            "mfa_totp_envelope": envelope,
        }
    )

    client = TestClient(app)
    assert client.post("/auth/forgot-password", json={"email": "mfa-reset@iws.lk"}).status_code == 200
    match = re.search(r"token=([A-Za-z0-9\-_]+)", sent_emails[-1]["body"])
    assert match is not None
    token = match.group(1)

    res = client.post("/auth/reset-password", json={"token": token, "password": new_pw})
    assert res.status_code == 200

    # Password reset MUST preserve MFA and force second factor upon subsequent login.
    after_user = db["users"].find_one({"_id": uid})
    assert after_user is not None
    assert after_user["mfa_enabled"] is True
    assert after_user["mfa_totp_envelope"] == envelope

    challenge_res = client.post("/auth/login", json={"email": "mfa-reset@iws.lk", "password": new_pw})
    assert challenge_res.status_code == 200
    cbody = challenge_res.json()
    assert cbody["mfa_required"] is True
    assert "totp" in cbody["methods"]
    assert not challenge_res.cookies.get(cfg.cookies.access_cookie_name)

    totp_code = pyotp.TOTP(raw_secret).now()
    mfa_ok = client.post(
        "/auth/mfa/verify",
        json={"mfa_token": cbody["mfa_token"], "code": totp_code, "method": "totp"},
    )
    assert mfa_ok.status_code == 200
