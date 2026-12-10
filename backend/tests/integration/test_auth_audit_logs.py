"""Integration tests for Task 039 structured auth audit trail persistence."""

import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _test_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "test-otp-pepper-for-audit-log-integration",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "100",
            "AUTH_LOGIN_MAX_ATTEMPTS": "3",
            "AUTH_LOGIN_LOCK_MINUTES": "15",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def audit_env(monkeypatch):
    client_db = mongomock.MongoClient()
    db = client_db["iws_lk_auth_audit_test"]
    cfg = _test_settings()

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

    app = create_app(custom_settings=cfg)
    return db, cfg, TestClient(app)


def test_auth_lifecycle_persists_redacted_audit_events(audit_env):
    db, cfg, client = audit_env
    uid = ObjectId()
    secret_pw = "AuditStrong!2026"
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Ruwan",
            "last_name": "Kumara",
            "email": "ruwan@iws.lk",
            "normalized_email": "ruwan@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(secret_pw),
            "password_scheme": "argon2id",
            "failed_login_attempts": 0,
        }
    )

    # 3 failed attempts + 1 locked attempt
    for idx in range(3):
        res = client.post(
            "/auth/login",
            json={"email": "ruwan@iws.lk", "password": f"BadPass!{idx}"},
            headers={"X-Forwarded-For": "203.0.113.55"},
        )
        assert res.status_code == 401
    locked = client.post(
        "/auth/login",
        json={"email": "ruwan@iws.lk", "password": secret_pw},
        headers={"X-Forwarded-For": "203.0.113.55"},
    )
    assert locked.status_code == 423

    # Clear lock and perform login -> refresh -> logout
    db["users"].update_one({"_id": uid}, {"$set": {"login_locked_until": None}})
    ok = client.post(
        "/auth/login",
        json={"email": "ruwan@iws.lk", "password": secret_pw},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/126.0.0.0",
            "X-Forwarded-For": "203.0.113.55",
        },
    )
    assert ok.status_code == 200
    csrf_val = client.cookies.get(cfg.cookies.csrf_cookie_name)

    ref = client.post(
        "/auth/refresh",
        headers={"X-CSRF-Token": csrf_val, "X-Forwarded-For": "203.0.113.55"},
    )
    assert ref.status_code == 200

    csrf_val2 = client.cookies.get(cfg.cookies.csrf_cookie_name)
    out = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf_val2, "X-Forwarded-For": "203.0.113.55"},
    )
    assert out.status_code == 200

    logs = list(db["auth_audit_logs"].find({"user_id": str(uid)}).sort("created_at", 1))
    event_types = [row["event_type"] for row in logs]
    assert event_types.count("login_failed") == 3
    assert "login_locked" in event_types
    assert "login_success" in event_types
    assert "suspicious_login" in event_types
    assert "session_refreshed" in event_types
    assert "logout" in event_types

    serialized_blob = str(logs)
    assert secret_pw not in serialized_blob
    assert "203.0.113.55" not in serialized_blob
    assert all(row["ip_prefix"] == "203.0.113.0/24" for row in logs)
    assert all(row["target_email_masked"] in (None, "r***@iws.lk") for row in logs)
