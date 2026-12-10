"""Integration tests for Task 044 authenticated MFA enrollment lifecycle endpoints."""

import mongomock
import pyotp
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _test_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "MFA_ENCRYPTION_KEY": "mfa-lifecycle-test-master-key-material-64-chars-long-value",
            "OTP_PEPPER": "mfa-lifecycle-otp-pepper-value-for-testing",
            "AUTH_RATE_LIMIT_MFA_USER": "50",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def mfa_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_mfa_lifecycle_test"]
    cfg = _test_settings()

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    app = create_app(custom_settings=cfg)
    return db, cfg, TestClient(app)


def test_totp_setup_enable_regenerate_and_disable_lifecycle(mfa_env):
    db, cfg, client = mfa_env
    uid = ObjectId()
    user_pw = "MfaEnrollStrong!2026"
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kavinda",
            "last_name": "Jayawardena",
            "email": "kavinda@iws.lk",
            "normalized_email": "kavinda@iws.lk",
            "role": "WORKER",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(user_pw),
            "password_scheme": "argon2id",
        }
    )

    login = client.post("/auth/login", json={"email": "kavinda@iws.lk", "password": user_pw})
    assert login.status_code == 200
    csrf = client.cookies.get(cfg.cookies.csrf_cookie_name)
    headers = {"X-CSRF-Token": csrf, "Origin": "http://localhost:5173"}

    st0 = client.get("/auth/mfa/status")
    assert st0.status_code == 200
    assert st0.json()["enabled"] is False

    setup = client.post("/api/v1/auth/mfa/totp/setup", headers=headers)
    assert setup.status_code == 200
    setup_body = setup.json()
    assert "<svg" in setup_body["qr_svg"]
    assert setup_body["otpauth_uri"].startswith("otpauth://totp/")
    manual_key = setup_body["manual_entry"]

    # Wrong code rejected
    bad_en = client.post("/auth/mfa/totp/enable", json={"code": "000000"}, headers=headers)
    assert bad_en.status_code == 400

    # Valid code enables MFA & returns 8 recovery codes once
    valid_code = pyotp.TOTP(manual_key).now()
    enabled = client.post("/auth/mfa/totp/enable", json={"code": valid_code}, headers=headers)
    assert enabled.status_code == 200
    en_body = enabled.json()
    assert en_body["enabled"] is True
    assert len(en_body["recovery_codes"]) == 8

    # Overwriting already active MFA via /setup is blocked
    assert client.post("/auth/mfa/totp/setup", headers=headers).status_code == 409

    # Regenerating recovery codes requires current password
    assert (
        client.post(
            "/auth/mfa/recovery-codes/regenerate",
            json={"current_password": "WrongPassword!2026"},
            headers=headers,
        ).status_code
        == 401
    )
    regen = client.post(
        "/api/v1/auth/mfa/recovery-codes/regenerate",
        json={"current_password": user_pw},
        headers=headers,
    )
    assert regen.status_code == 200
    assert regen.json()["count"] == 8
    assert set(regen.json()["recovery_codes"]) != set(en_body["recovery_codes"])

    # Disabling MFA requires current password and clears sensitive fields
    assert (
        client.post(
            "/auth/mfa/disable",
            json={"current_password": "WrongPassword!2026"},
            headers=headers,
        ).status_code
        == 401
    )
    dis = client.post(
        "/auth/mfa/disable",
        json={"current_password": user_pw},
        headers=headers,
    )
    assert dis.status_code == 200
    assert dis.json()["enabled"] is False

    stored = db["users"].find_one({"_id": uid})
    assert stored["mfa_enabled"] is False
    assert "mfa_totp_envelope" not in stored
    assert "mfa_recovery_hashes" not in stored
    audit_types = [r["event_type"] for r in db["auth_audit_logs"].find({"user_id": str(uid)})]
    assert "mfa_enabled" in audit_types
    assert "mfa_disabled" in audit_types
