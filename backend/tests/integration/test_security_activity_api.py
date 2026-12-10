"""Integration tests for Task 040 self-service and admin security activity endpoints."""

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
            "OTP_PEPPER": "test-otp-pepper-for-security-activity-api",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "100",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def activity_env(monkeypatch):
    client_db = mongomock.MongoClient()
    db = client_db["iws_lk_security_activity_test"]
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
    return db, app


def _insert_user(db, *, email: str, role: str = "CLIENT") -> dict:
    doc = {
        "_id": ObjectId(),
        "first_name": "Dilshan",
        "last_name": "Fernando",
        "email": email,
        "normalized_email": email,
        "role": role,
        "status": "Active",
        "email_verified": True,
        "password": hash_password("ActivityPass!2026"),
        "password_scheme": "argon2id",
        "failed_login_attempts": 0,
    }
    if role == "ADMIN":
        doc["admin_role"] = "ADMIN"
    db["users"].insert_one(doc)
    return doc


def test_user_security_activity_is_strictly_self_scoped_and_admin_feed_is_protected(activity_env):
    db, app = activity_env
    user_a = _insert_user(db, email="user-a@iws.lk", role="CLIENT")
    user_b = _insert_user(db, email="user-b@iws.lk", role="WORKER")
    _insert_user(db, email="audit-admin@iws.lk", role="ADMIN")

    anon = TestClient(app)
    assert anon.get("/auth/security-activity").status_code == 401
    assert anon.get("/admin/security-events").status_code == 401

    client_a = TestClient(app)
    login_a = client_a.post(
        "/auth/login",
        json={"email": "user-a@iws.lk", "password": "ActivityPass!2026"},
        headers={"X-Forwarded-For": "203.0.113.10"},
    )
    assert login_a.status_code == 200
    tok_a = login_a.json()["access_token"]
    csrf_a = client_a.cookies.get("iws_csrf")
    assert client_a.post("/auth/refresh", headers={"X-CSRF-Token": csrf_a}).status_code == 200

    client_b = TestClient(app)
    login_b = client_b.post(
        "/auth/login",
        json={"email": "user-b@iws.lk", "password": "ActivityPass!2026"},
        headers={"X-Forwarded-For": "198.51.100.20"},
    )
    assert login_b.status_code == 200
    tok_b = login_b.json()["access_token"]

    act_a = client_a.get("/api/v1/auth/security-activity", headers={"Authorization": f"Bearer {tok_a}"})
    assert act_a.status_code == 200
    payload_a = act_a.json()
    assert payload_a["total"] >= 2
    assert all(ev["ip_prefix"] in ("203.0.113.0/24", "unknown") for ev in payload_a["events"])
    assert "user_id" not in payload_a["events"][0]

    # User B must only see their own events (never User A's 203.0.113.0/24 or session refresh)
    act_b = client_b.get("/auth/security-activity", headers={"Authorization": f"Bearer {tok_b}"})
    assert act_b.status_code == 200
    payload_b = act_b.json()
    assert payload_b["total"] == 1
    assert payload_b["events"][0]["event_type"] == "login_success"
    assert payload_b["events"][0]["ip_prefix"] == "198.51.100.0/24"
    assert db["auth_audit_logs"].count_documents({"user_id": str(user_a["_id"])}) >= 2
    assert db["auth_audit_logs"].count_documents({"user_id": str(user_b["_id"])}) == 1

    # Regular users cannot read /admin/security-events
    assert client_a.get("/admin/security-events", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 403

    admin_c = TestClient(app)
    admin_login = admin_c.post(
        "/auth/admin/login",
        json={"email": "audit-admin@iws.lk", "password": "ActivityPass!2026"},
    )
    assert admin_login.status_code == 200
    admin_tok = admin_login.json()["access_token"]

    admin_events = admin_c.get(
        "/admin/security-events?event_type=session_refreshed",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert admin_events.status_code == 200
    ev_body = admin_events.json()
    assert ev_body["total"] == 1
    assert ev_body["events"][0]["user_id"] == str(user_a["_id"])
    assert ev_body["events"][0]["target_email_masked"] == "u***@iws.lk"
