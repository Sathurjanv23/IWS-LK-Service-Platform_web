"""Security regression tests confirming notifications and fail-safe email alerts on credential changes."""

import re

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.modules.identity.audit_domain import AuthAuditEventType
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch, *, fail_email: bool = False):
    db = mongomock.MongoClient()["iws_cred_alert_test"]
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "cred-alert-secret-key-at-least-64-characters-long-for-testing-use",
            "OTP_PEPPER": "cred-alert-otp-pepper-value-for-testing",
            "AUTH_RATE_LIMIT_RECOVERY_TARGET": "20",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_MFA_USER": "100",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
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

    sent_recovery: list[dict[str, str]] = []
    sent_alerts: list[tuple[str, str, str]] = []

    monkeypatch.setattr(
        auth_routes,
        "send_email",
        lambda to_email, subject, body, **_k: sent_recovery.append(
            {"to": to_email, "subject": subject, "body": body}
        )
        or True,
    )

    def _alert_sender(to_email: str, subject: str, html_body: str) -> bool:
        if fail_email:
            raise RuntimeError("SMTP temporarily unavailable")
        sent_alerts.append((to_email, subject, html_body))
        return True

    monkeypatch.setattr(security_alerts, "send_email", _alert_sender)

    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kusal",
            "last_name": "Mendis",
            "email": "kusal-alerts@iws.lk",
            "normalized_email": "kusal-alerts@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password("InitialStrong!2026"),
            "password_scheme": "argon2id",
        }
    )
    return db, cfg, TestClient(create_app(custom_settings=cfg)), str(uid), sent_recovery, sent_alerts


def test_password_reset_and_change_dispatch_security_notifications_and_emails(monkeypatch):
    db, cfg, client, uid, sent_recovery, sent_alerts = _build_env(monkeypatch)

    # 1. Forgot/Reset password emits SECURITY_ALERT notification + confirmation email
    assert client.post("/auth/forgot-password", json={"email": "kusal-alerts@iws.lk"}).status_code == 200
    reset_tok = re.search(r"token=([A-Za-z0-9\-_]+)", sent_recovery[-1]["body"]).group(1)

    res_reset = client.post(
        "/auth/reset-password",
        json={
            "token": reset_tok,
            "password": "ResetStronger!2026",
            "confirm_password": "ResetStronger!2026",
        },
        headers={"User-Agent": "Chrome/128.0", "X-Forwarded-For": "203.0.113.15"},
    )
    assert res_reset.status_code == 200
    reset_alerts = list(
        db["notifications"].find(
            {"user_id": uid, "type": "SECURITY_ALERT", "event_code": AuthAuditEventType.CREDENTIAL_RESET.value}
        )
    )
    assert len(reset_alerts) == 1
    assert len(sent_alerts) == 1
    assert sent_alerts[0][0] == "kusal-alerts@iws.lk"
    assert "203.0.113.0/24" in sent_alerts[0][2]
    assert "203.0.113.15" not in sent_alerts[0][2]

    # 2. Authenticated change-password emits CREDENTIAL_CHANGED notification + alert email
    login = client.post(
        "/auth/login",
        json={"email": "kusal-alerts@iws.lk", "password": "ResetStronger!2026"},
        headers={"User-Agent": "Chrome/128.0", "X-Forwarded-For": "203.0.113.15"},
    )
    assert login.status_code == 200
    csrf_val = login.cookies.get(cfg.cookies.csrf_cookie_name) or ""

    res_change = client.post(
        "/auth/change-password",
        json={
            "current_password": "ResetStronger!2026",
            "new_password": "ChangedStrongest!2026",
            "confirm_password": "ChangedStrongest!2026",
            "keep_current_session": True,
        },
        headers={
            "X-CSRF-Token": csrf_val,
            "Origin": "http://localhost:5173",
            "User-Agent": "Chrome/128.0",
            "X-Forwarded-For": "203.0.113.15",
        },
    )
    assert res_change.status_code == 200
    change_alerts = list(
        db["notifications"].find(
            {"user_id": uid, "type": "SECURITY_ALERT", "event_code": AuthAuditEventType.CREDENTIAL_CHANGED.value}
        )
    )
    assert len(change_alerts) == 1
    assert len(sent_alerts) == 2


def test_security_alert_email_failure_never_breaks_password_reset(monkeypatch):
    db, _, client, uid, sent_recovery, _ = _build_env(monkeypatch, fail_email=True)
    assert client.post("/auth/forgot-password", json={"email": "kusal-alerts@iws.lk"}).status_code == 200
    reset_tok = re.search(r"token=([A-Za-z0-9\-_]+)", sent_recovery[-1]["body"]).group(1)

    res = client.post(
        "/auth/reset-password",
        json={
            "token": reset_tok,
            "password": "FailSafeReset!2026",
            "confirm_password": "FailSafeReset!2026",
        },
    )
    assert res.status_code == 200
    assert (
        db["notifications"].count_documents(
            {"user_id": uid, "type": "SECURITY_ALERT", "event_code": AuthAuditEventType.CREDENTIAL_RESET.value}
        )
        == 1
    )
