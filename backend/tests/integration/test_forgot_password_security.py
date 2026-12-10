"""Integration tests for Task 049 anti-enumeration password recovery requests."""

import re

import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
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
            "OTP_PEPPER": "forgot-password-test-pepper-value",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "AUTH_RATE_LIMIT_RECOVERY_TARGET": "10",
            "AUTH_RATE_LIMIT_LOGIN_IP": "25",
        }
    )


@pytest.fixture
def recovery_request_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_forgot_password_test"]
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

    return db, cfg, create_app(custom_settings=cfg), sent_emails


def test_forgot_password_uniform_anti_enumeration_and_status_guards(recovery_request_env):
    db, _cfg, app, sent_emails = recovery_request_env
    pw = "RecoveryStrongPass!2026"
    active_uid = ObjectId()
    db["users"].insert_many(
        [
            {
                "_id": active_uid,
                "email": "active-rec@iws.lk",
                "normalized_email": "active-rec@iws.lk",
                "role": "CLIENT",
                "status": "Active",
                "email_verified": True,
                "password": hash_password(pw),
            },
            {
                "_id": ObjectId(),
                "email": "unverified-rec@iws.lk",
                "normalized_email": "unverified-rec@iws.lk",
                "role": "CLIENT",
                "status": "Pending",
                "email_verified": False,
                "password": hash_password(pw),
            },
            {
                "_id": ObjectId(),
                "email": "suspended-rec@iws.lk",
                "normalized_email": "suspended-rec@iws.lk",
                "role": "CLIENT",
                "status": "Suspended",
                "email_verified": True,
                "password": hash_password(pw),
            },
            {
                "_id": ObjectId(),
                "email": "disabled-rec@iws.lk",
                "normalized_email": "disabled-rec@iws.lk",
                "role": "CLIENT",
                "status": "Disabled",
                "email_verified": True,
                "password": hash_password(pw),
            },
        ]
    )

    client = TestClient(app)
    expected_msg = {"message": "If an account with this email exists, a password reset link has been sent."}

    # Unknown, unverified, suspended, and disabled accounts all receive the exact same response.
    for probe_email in (
        "nonexistent@iws.lk",
        "unverified-rec@iws.lk",
        "suspended-rec@iws.lk",
        "disabled-rec@iws.lk",
    ):
        res = client.post("/api/v1/auth/forgot-password", json={"email": probe_email})
        assert res.status_code == 200
        assert res.json() == expected_msg

    assert len(sent_emails) == 0
    assert db["auth_tokens"].count_documents({}) == 0

    # Active verified account triggers email + hashed single-use user-bound token.
    ok_res = client.post("/api/v1/auth/forgot-password", json={"email": "Active-Rec@iws.lk"})
    assert ok_res.status_code == 200
    assert ok_res.json() == expected_msg
    assert len(sent_emails) == 1
    match = re.search(r"token=([A-Za-z0-9\-_]+)", sent_emails[0]["body"])
    assert match is not None
    raw_token_1 = match.group(1)

    stored_doc = db["auth_tokens"].find_one({"destination": "active-rec@iws.lk"})
    assert stored_doc is not None
    assert stored_doc["user_id"] == str(active_uid)
    assert stored_doc["purpose"] == "credential_recovery"
    assert stored_doc["token_hash"] != raw_token_1
    assert db["tokens"].count_documents({}) == 0

    # Issuing a second recovery token supersedes the first token cleanly.
    ok_res_2 = client.post("/auth/forgot-password", json={"email": "active-rec@iws.lk"})
    assert ok_res_2.status_code == 200
    assert len(sent_emails) == 2
    match_2 = re.search(r"token=([A-Za-z0-9\-_]+)", sent_emails[1]["body"])
    assert match_2 is not None
    raw_token_2 = match_2.group(1)
    assert raw_token_1 != raw_token_2

    bad_old = client.post(
        "/auth/reset-password",
        json={"token": raw_token_1, "password": "NewRecoveryPass!2026"},
    )
    assert bad_old.status_code == 400
