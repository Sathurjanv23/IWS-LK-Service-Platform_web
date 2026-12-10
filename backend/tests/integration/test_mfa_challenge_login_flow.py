"""Integration tests for Task 045 MFA login challenge enforcement and verification."""

from datetime import datetime, timezone

import mongomock
import pyotp
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.security import security_alerts
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.recovery_codes import generate_recovery_code_set
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService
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
            "MFA_ENCRYPTION_KEY": "mfa-challenge-flow-master-key-material-64-chars-long-value",
            "OTP_PEPPER": "mfa-challenge-flow-otp-pepper-value-for-testing",
            "AUTH_RATE_LIMIT_LOGIN_IP": "100",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "100",
            "AUTH_RATE_LIMIT_MFA_USER": "50",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
        }
    )


@pytest.fixture
def challenge_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_mfa_challenge_flow_test"]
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
    return db, cfg, app


def _seed_mfa_user(db, cfg, *, email: str, role: str = "CLIENT") -> tuple[ObjectId, str, list[str]]:
    uid = ObjectId()
    uid_str = str(uid)
    doc = {
        "_id": uid,
        "first_name": "Sithum",
        "last_name": "Ranaweera",
        "email": email,
        "normalized_email": email,
        "role": role,
        "status": "Active",
        "email_verified": True,
        "password": hash_password("MfaFlowStrong!2026"),
        "password_scheme": "argon2id",
        "mfa_enabled": False,
    }
    if role == "ADMIN":
        doc["admin_role"] = "ADMIN"
    db["users"].insert_one(doc)

    totp_svc = TotpService(cfg.MFA_ENCRYPTION_KEY)
    enc, bundle = totp_svc.generate_provisioning(user_id=uid_str, email=email)
    recovery = generate_recovery_code_set(user_id=uid_str, pepper=cfg.OTP_PEPPER, count=8)
    MongoMfaRepository(db).activate_totp(
        uid_str,
        encrypted_envelope=enc,
        first_used_slot=1,
        recovery_hashes=list(recovery.digests),
        now=datetime.now(timezone.utc),
    )
    return uid, bundle.manual_entry, list(recovery.plaintext_codes)


def test_login_mfa_challenge_totp_replay_block_and_recovery_single_use(challenge_env):
    db, cfg, app = challenge_env
    uid, secret_b32, recovery_codes = _seed_mfa_user(db, cfg, email="mfa.login@iws.lk")
    client = TestClient(app)

    login = client.post(
        "/auth/login",
        json={"email": "mfa.login@iws.lk", "password": "MfaFlowStrong!2026"},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["mfa_required"] is True
    assert body["mfa_token"]
    assert "access_token" not in body
    assert "token" not in body
    assert "totp" in body["methods"] and "recovery" in body["methods"]
    assert not client.cookies.get(cfg.cookies.refresh_cookie_name)

    mfa_token = body["mfa_token"]
    # Partial challenge token must fail closed across all protected endpoints
    assert client.get("/auth/sessions", headers={"Authorization": f"Bearer {mfa_token}"}).status_code == 401
    assert client.get("/auth/mfa/status", headers={"Authorization": f"Bearer {mfa_token}"}).status_code == 401

    # Disallowed cross-origin verify must fail closed on Origin check
    evil = client.post(
        "/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": "000000"},
        headers={"Origin": "https://evil.example"},
    )
    assert evil.status_code == 403

    # Wrong code fails and logs audit entry
    bad = client.post(
        "/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": "000000"},
    )
    assert bad.status_code == 401
    assert db["auth_audit_logs"].count_documents({"user_id": str(uid), "event_type": "mfa_challenge_failed"}) == 1

    # Valid TOTP exchanges partial challenge for real session + cookies
    totp_code = pyotp.TOTP(secret_b32).now()
    ok = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": totp_code},
    )
    assert ok.status_code == 200
    ok_body = ok.json()
    assert ok_body["access_token"]
    assert client.cookies.get(cfg.cookies.refresh_cookie_name)
    decoded = AccessTokenService(cfg.auth).verify_token(ok_body["access_token"], expected_use=TokenUse.ACCESS)
    assert "mfa" in decoded.amr and "totp" in decoded.amr

    # Replaying exact same TOTP code in same slot fails closed
    client2 = TestClient(app)
    login2 = client2.post(
        "/auth/login",
        json={"email": "mfa.login@iws.lk", "password": "MfaFlowStrong!2026"},
    )
    replay = client2.post(
        "/auth/mfa/verify",
        json={"mfa_token": login2.json()["mfa_token"], "code": totp_code},
    )
    assert replay.status_code == 401

    # Single-use recovery code works once and cannot be reused
    rec_ok = client2.post(
        "/auth/mfa/verify",
        json={"mfa_token": login2.json()["mfa_token"], "code": recovery_codes[0], "method": "recovery"},
    )
    assert rec_ok.status_code == 200
    assert (
        client2.post(
            "/auth/mfa/verify",
            json={"mfa_token": login2.json()["mfa_token"], "code": recovery_codes[0], "method": "recovery"},
        ).status_code
        == 401
    )


def test_admin_magic_link_and_oauth_all_require_mfa_when_enrolled(challenge_env):
    db, cfg, app = challenge_env
    _, secret_b32, _ = _seed_mfa_user(db, cfg, email="mfa.admin@iws.lk", role="ADMIN")
    uid_user, _, _ = _seed_mfa_user(db, cfg, email="mfa.oauth@iws.lk", role="CLIENT")

    client = TestClient(app)
    admin_res = client.post(
        "/auth/admin/login",
        json={"email": "mfa.admin@iws.lk", "password": "MfaFlowStrong!2026"},
    )
    assert admin_res.status_code == 200
    assert admin_res.json()["mfa_required"] is True
    assert not client.cookies.get(cfg.cookies.refresh_cookie_name)

    admin_done = client.post(
        "/auth/mfa/verify",
        json={"mfa_token": admin_res.json()["mfa_token"], "code": pyotp.TOTP(secret_b32).now()},
    )
    assert admin_done.status_code == 200
    assert admin_done.json()["user"]["admin_role"] == "ADMIN"

    # Magic link must return MFA challenge instead of bypassing MFA
    tok_svc = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER)
    magic = tok_svc.issue_secret_token(
        purpose=AuthTokenPurpose.MAGIC_LOGIN,
        destination="mfa.oauth@iws.lk",
        ttl_minutes=10,
    )
    ml_res = TestClient(app).post("/auth/verify-magic-link", json={"token": magic.plaintext_value})
    assert ml_res.status_code == 200
    assert ml_res.json()["mfa_required"] is True

    # OAuth exchange must return MFA challenge instead of bypassing MFA
    oauth = tok_svc.issue_secret_token(
        purpose=AuthTokenPurpose.OAUTH_EXCHANGE,
        destination="mfa.oauth@iws.lk",
        user_id=str(uid_user),
        ttl_minutes=2,
    )
    oa_res = TestClient(app).post("/auth/oauth/exchange", json={"code": oauth.plaintext_value})
    assert oa_res.status_code == 200
    assert oa_res.json()["mfa_required"] is True
