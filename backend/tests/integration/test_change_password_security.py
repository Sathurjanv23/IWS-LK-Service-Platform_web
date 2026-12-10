"""Integration tests for Task 051 hardened change-password routes and session invalidation."""

import mongomock
import pyotp
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.infrastructure.security.totp_service import TotpService
from app.routes import auth_routes
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from passlib.hash import bcrypt


def _build_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "change-password-test-pepper-value",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "AUTH_RATE_LIMIT_MFA_USER": "50",
            "AUTH_RATE_LIMIT_LOGIN_IP": "50",
        }
    )


@pytest.fixture
def change_pw_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_change_password_test"]
    cfg = _build_settings()

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    return db, cfg, create_app(custom_settings=cfg)


def _csrf_headers(client: TestClient, cfg: EnterpriseSettings) -> dict[str, str]:
    return {
        "X-CSRF-Token": client.cookies.get(cfg.cookies.csrf_cookie_name) or "",
        "Origin": "http://localhost:5173",
    }


def test_change_password_verifies_current_rehashes_to_argon2id_and_invalidates_sessions(change_pw_env):
    db, cfg, app = change_pw_env
    legacy_pw = "LegacyBcryptPass!2026"
    mid_pw = "ArgonRotatedPass!2026"
    final_pw = "FinalAllRevokedPass!2026"
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Dilshan",
            "last_name": "Kariyawasam",
            "email": "dilshan-cpw@iws.lk",
            "normalized_email": "dilshan-cpw@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": bcrypt.hash(legacy_pw),
            "password_scheme": "bcrypt",
        }
    )

    device_a = TestClient(app)
    device_b = TestClient(app)
    assert device_a.post("/auth/login", json={"email": "dilshan-cpw@iws.lk", "password": legacy_pw}).status_code == 200
    login_b = device_b.post("/auth/login", json={"email": "dilshan-cpw@iws.lk", "password": legacy_pw})
    assert login_b.status_code == 200
    bearer_b = login_b.json()["access_token"]

    # Wrong current password rejected cleanly.
    bad_cur = device_a.put(
        "/api/v1/user/change-password",
        json={"current_password": "WrongPassword!99", "new_password": mid_pw, "confirm_password": mid_pw},
        headers=_csrf_headers(device_a, cfg),
    )
    assert bad_cur.status_code == 400

    # Reusing the exact same password rejected cleanly.
    same_pw = device_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": legacy_pw, "new_password": legacy_pw, "confirm_password": legacy_pw},
        headers=_csrf_headers(device_a, cfg),
    )
    assert same_pw.status_code == 400

    # Valid change via legacy /api/v1/user/change-password keeping current session revokes Device B only.
    ok_keep = device_a.put(
        "/api/v1/user/change-password",
        json={
            "current_password": legacy_pw,
            "new_password": mid_pw,
            "confirm_password": mid_pw,
            "keep_current_session": True,
        },
        headers=_csrf_headers(device_a, cfg),
    )
    assert ok_keep.status_code == 200
    assert ok_keep.json()["revoked_sessions"] == 1
    assert device_a.get("/api/v1/auth/sessions").status_code == 200
    assert device_b.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {bearer_b}"}).status_code == 401
    assert db["users"].find_one({"_id": uid})["password_scheme"] == "argon2id"

    # Full invalidation when keep_current_session=False clears cookies & invalidates current session too.
    ok_all = device_a.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": mid_pw,
            "new_password": final_pw,
            "confirm_password": final_pw,
            "keep_current_session": False,
        },
        headers=_csrf_headers(device_a, cfg),
    )
    assert ok_all.status_code == 200
    assert ok_all.json()["revoked_sessions"] >= 1
    assert device_a.get("/api/v1/auth/sessions").status_code == 401

    assert db["auth_audit_logs"].count_documents({"user_id": str(uid), "event_type": "credential_changed"}) >= 2


def test_passwordless_oauth_account_requires_stepup_mfa_to_set_password(change_pw_env):
    db, cfg, app = change_pw_env
    oauth_only_uid = ObjectId()
    oauth_mfa_uid = ObjectId()
    envelope, bundle = TotpService(cfg.MFA_ENCRYPTION_KEY).generate_provisioning(
        user_id=str(oauth_mfa_uid),
        email="oauth-mfa-pw@iws.lk",
    )

    db["users"].insert_many(
        [
            {
                "_id": oauth_only_uid,
                "first_name": "Google",
                "last_name": "Only",
                "email": "oauth-only-pw@iws.lk",
                "normalized_email": "oauth-only-pw@iws.lk",
                "role": "CLIENT",
                "status": "Active",
                "email_verified": True,
                "auth_provider": "google",
                "google_sub": "sub-only-1",
            },
            {
                "_id": oauth_mfa_uid,
                "first_name": "Google",
                "last_name": "Mfa",
                "email": "oauth-mfa-pw@iws.lk",
                "normalized_email": "oauth-mfa-pw@iws.lk",
                "role": "CLIENT",
                "status": "Active",
                "email_verified": True,
                "auth_provider": "google",
                "google_sub": "sub-mfa-1",
                "mfa_enabled": True,
                "mfa_totp_envelope": envelope,
            },
        ]
    )

    # Simulate valid active sessions via cookie login helper or temporary password check?
    # Use email OTP login or direct session issuance to avoid bypassing auth stack.
    from app.infrastructure.security.session_issuer import issue_login_session
    from starlette.requests import Request
    from starlette.responses import Response

    def _mint_headers_for(user_doc: dict) -> dict[str, str]:
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/auth/login",
            "headers": [(b"user-agent", b"pytest-browser")],
            "client": ("127.0.0.1", 50000),
        }
        req = Request(scope)
        resp = Response()
        issued = issue_login_session(
            req,
            resp,
            user=user_doc,
            role="CLIENT",
            cfg=cfg,
            db=db,
            amr=("federated", "google"),
        )
        return {
            "Authorization": f"Bearer {issued.access_token}",
            "Origin": "http://localhost:5173",
        }

    client_no_mfa = TestClient(app)
    hdrs_no_mfa = _mint_headers_for(db["users"].find_one({"_id": oauth_only_uid}))
    no_mfa_res = client_no_mfa.post(
        "/auth/change-password",
        json={"new_password": "AddedLocalPassword!2026", "confirm_password": "AddedLocalPassword!2026"},
        headers=hdrs_no_mfa,
    )
    assert no_mfa_res.status_code == 400

    client_with_mfa = TestClient(app)
    hdrs_with_mfa = _mint_headers_for(db["users"].find_one({"_id": oauth_mfa_uid}))
    missing_code = client_with_mfa.post(
        "/auth/change-password",
        json={"new_password": "AddedLocalPassword!2026", "confirm_password": "AddedLocalPassword!2026"},
        headers=hdrs_with_mfa,
    )
    assert missing_code.status_code == 401

    totp_code = pyotp.TOTP(bundle.manual_entry).now()
    stepup_ok = client_with_mfa.post(
        "/auth/change-password",
        json={
            "new_password": "AddedLocalPassword!2026",
            "confirm_password": "AddedLocalPassword!2026",
            "code": totp_code,
        },
        headers=hdrs_with_mfa,
    )
    assert stepup_ok.status_code == 200
    assert db["users"].find_one({"_id": oauth_mfa_uid})["password_scheme"] == "argon2id"

    login_check = client_with_mfa.post(
        "/auth/login",
        json={"email": "oauth-mfa-pw@iws.lk", "password": "AddedLocalPassword!2026"},
    )
    assert login_check.status_code == 200
    assert login_check.json()["mfa_required"] is True
