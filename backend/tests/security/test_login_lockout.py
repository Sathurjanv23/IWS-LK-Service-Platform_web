"""Security regression tests for Task 037 bounded login throttling and temporary lockout."""

from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_test_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "test-otp-pepper-value-for-lockout-suite",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "100",
            "AUTH_LOGIN_MAX_ATTEMPTS": "5",
            "AUTH_LOGIN_LOCK_MINUTES": "15",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def lockout_env(monkeypatch):
    client_db = mongomock.MongoClient()
    db = client_db["iws_lk_lockout_test"]
    cfg = _build_test_settings()

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_logs"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)

    app = create_app(custom_settings=cfg)
    return db, TestClient(app)


def _seed_user(db, *, email: str, role: str = "CLIENT", password: str = "ValidSecret!2026") -> dict:
    doc = {
        "_id": ObjectId(),
        "first_name": "Kasun",
        "last_name": "Perera",
        "email": email,
        "normalized_email": email.strip().lower(),
        "role": role,
        "status": "Active",
        "email_verified": True,
        "password": hash_password(password) if password else "",
        "password_scheme": "argon2id" if password else "none",
        "failed_login_attempts": 0,
        "login_locked_until": None,
    }
    if role == "ADMIN":
        doc["admin_role"] = "ADMIN"
    db["users"].insert_one(doc)
    return doc


def test_user_login_locks_temporarily_after_five_failures_and_recovers(lockout_env):
    db, client = lockout_env
    user = _seed_user(db, email="worker.lock@iws.lk")

    # Attempts 1..5 fail cleanly with 401 and atomically increment failure counter
    for idx in range(5):
        res = client.post(
            "/auth/login",
            json={"email": "worker.lock@iws.lk", "password": f"WrongPass!{idx}"},
        )
        assert res.status_code == 401

    stored = db["users"].find_one({"_id": user["_id"]})
    assert stored["failed_login_attempts"] == 5
    assert stored["login_locked_until"] is not None
    # Temporary throttling never mutates account lifecycle status
    assert stored["status"] == "Active"

    # Attempt 6 fails closed with 423 Locked + Retry-After even with valid password
    locked_res = client.post(
        "/auth/login",
        json={"email": "worker.lock@iws.lk", "password": "ValidSecret!2026"},
    )
    assert locked_res.status_code == 423
    assert int(locked_res.headers["retry-after"]) >= 1
    assert "temporarily locked" in locked_res.json()["detail"].lower()
    assert not client.cookies.get("iws_refresh")

    # Once temporary lock expires, valid login succeeds and resets counters
    expired = datetime.now(timezone.utc) - timedelta(minutes=1)
    db["users"].update_one({"_id": user["_id"]}, {"$set": {"login_locked_until": expired}})

    ok_res = client.post(
        "/auth/login",
        json={"email": "worker.lock@iws.lk", "password": "ValidSecret!2026"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["access_token"]

    reset_doc = db["users"].find_one({"_id": user["_id"]})
    assert reset_doc["failed_login_attempts"] == 0
    assert reset_doc["login_locked_until"] is None
    assert reset_doc["last_login_at"] is not None


def test_expired_lock_resets_failure_window_on_subsequent_mistake(lockout_env):
    db, client = lockout_env
    user = _seed_user(db, email="recover.window@iws.lk")
    expired = datetime.now(timezone.utc) - timedelta(minutes=2)
    db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": {"failed_login_attempts": 5, "login_locked_until": expired}},
    )

    first_after_expiry = client.post(
        "/auth/login",
        json={"email": "recover.window@iws.lk", "password": "WrongAgain!2026"},
    )
    assert first_after_expiry.status_code == 401
    refreshed = db["users"].find_one({"_id": user["_id"]})
    assert refreshed["failed_login_attempts"] == 1
    assert refreshed["login_locked_until"] is None


def test_admin_login_temporary_lockout_and_audit_log(lockout_env):
    db, client = lockout_env
    admin = _seed_user(db, email="sec.admin@iws.lk", role="ADMIN")

    for _ in range(5):
        res = client.post(
            "/auth/admin/login",
            json={"email": "sec.admin@iws.lk", "password": "WrongAdmin!2026"},
        )
        assert res.status_code == 401

    locked = client.post(
        "/auth/admin/login",
        json={"email": "sec.admin@iws.lk", "password": "ValidSecret!2026"},
    )
    assert locked.status_code == 423
    assert int(locked.headers["retry-after"]) >= 1
    assert db["users"].find_one({"_id": admin["_id"]})["status"] == "Active"
    assert db["audit_logs"].count_documents({"action": "ADMIN_LOGIN_FAILED", "email": "sec.admin@iws.lk"}) == 5


def test_missing_or_passwordless_user_runs_dummy_argon2_verification(lockout_env, monkeypatch):
    db, client = lockout_env
    _seed_user(db, email="oauth.only@iws.lk", role="CLIENT", password="")

    dummy_calls = []
    monkeypatch.setattr(
        auth_routes,
        "verify_dummy_password",
        lambda candidate: dummy_calls.append(candidate),
    )

    r1 = client.post("/auth/login", json={"email": "nobody@iws.lk", "password": "Probe!2026"})
    r2 = client.post("/auth/login", json={"email": "oauth.only@iws.lk", "password": "Probe!2026"})
    r3 = client.post("/auth/admin/login", json={"email": "noadmin@iws.lk", "password": "Probe!2026"})

    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 401
    assert len(dummy_calls) == 3
