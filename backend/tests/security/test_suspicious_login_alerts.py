"""Integration security tests for Task 038 suspicious login notifications and email alerts."""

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
            "OTP_PEPPER": "test-otp-pepper-for-suspicious-login-suite",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "100",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def alert_env(monkeypatch):
    client_db = mongomock.MongoClient()
    db = client_db["iws_lk_suspicious_login_test"]
    cfg = _test_settings()

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_logs"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)

    sent_emails = []
    monkeypatch.setattr(
        security_alerts,
        "send_email",
        lambda to_email, subject, html_body: sent_emails.append((to_email, subject, html_body)) or True,
    )

    app = create_app(custom_settings=cfg)
    return db, TestClient(app), sent_emails


def _insert_verified_user(db, *, email: str, role: str = "CLIENT") -> dict:
    doc = {
        "_id": ObjectId(),
        "first_name": "Nimal",
        "last_name": "Silva",
        "email": email,
        "normalized_email": email,
        "role": role,
        "status": "Active",
        "email_verified": True,
        "password": hash_password("SecureLogin!2026"),
        "password_scheme": "argon2id",
        "failed_login_attempts": 0,
    }
    db["users"].insert_one(doc)
    return doc


def test_novel_device_and_network_emits_notification_and_masked_email_alert(alert_env):
    db, client, sent_emails = alert_env
    user = _insert_verified_user(db, email="alert.user@iws.lk")
    uid = str(user["_id"])

    # First login from Chrome/Windows on 203.0.113.42 -> expected, zero security alert
    r1 = client.post(
        "/auth/login",
        json={"email": "alert.user@iws.lk", "password": "SecureLogin!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/126.0.0.0",
            "X-Forwarded-For": "203.0.113.42",
        },
    )
    assert r1.status_code == 200
    assert db["notifications"].count_documents({"user_id": uid, "type": "SECURITY_ALERT"}) == 0
    assert len(sent_emails) == 0

    # Login from brand-new Firefox/Linux on 198.51.100.77 -> SECURITY_ALERT triggered with masked IP
    r2 = client.post(
        "/auth/login",
        json={"email": "alert.user@iws.lk", "password": "SecureLogin!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/128.0",
            "X-Forwarded-For": "198.51.100.77",
        },
    )
    assert r2.status_code == 200
    alerts = list(db["notifications"].find({"user_id": uid, "type": "SECURITY_ALERT"}))
    assert len(alerts) == 1
    assert alerts[0]["device_label"] == "Firefox on Linux"
    assert alerts[0]["ip_prefix"] == "198.51.100.0/24"
    assert "198.51.100.77" not in alerts[0]["message"]
    assert "new_device_and_network" in alerts[0]["reasons"]

    assert len(sent_emails) == 1
    to_email, subject, body = sent_emails[0]
    assert to_email == "alert.user@iws.lk"
    assert "Security Alert" in subject
    assert "198.51.100.0/24" in body
    assert "198.51.100.77" not in body


def test_login_after_burst_failures_records_alert_and_email_failure_does_not_block_login(alert_env, monkeypatch):
    db, client, _ = alert_env
    user = _insert_verified_user(db, email="burst.user@iws.lk")
    uid = str(user["_id"])

    # Establish known browser + 3 failed attempts prior to success
    for _ in range(3):
        bad = client.post(
            "/auth/login",
            json={"email": "burst.user@iws.lk", "password": "Wrong!2026"},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/126.0.0.0",
                "X-Forwarded-For": "203.0.113.10",
            },
        )
        assert bad.status_code == 401

    monkeypatch.setattr(
        security_alerts,
        "send_email",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("smtp offline")),
    )

    ok = client.post(
        "/auth/login",
        json={"email": "burst.user@iws.lk", "password": "SecureLogin!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/126.0.0.0",
            "X-Forwarded-For": "203.0.113.10",
        },
    )
    assert ok.status_code == 200
    alerts = list(db["notifications"].find({"user_id": uid, "type": "SECURITY_ALERT"}))
    assert len(alerts) == 1
    assert "login_after_burst_failures" in alerts[0]["reasons"]
