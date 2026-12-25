"""Security regression tests enforcing single-use consumption & attempt caps on mfa_token."""

from datetime import datetime, timedelta, timezone

import mongomock
import pyotp
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.security import security_alerts
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.recovery_codes import generate_recovery_code_set
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient()["iws_mfa_single_use_test"]
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "mfa-single-use-secret-key-at-least-64-characters-long-for-testing",
            "MFA_ENCRYPTION_KEY": "mfa-single-use-cipher-master-key-material-64-chars-long-value",
            "OTP_PEPPER": "mfa-single-use-otp-pepper-value-for-testing",
            "AUTH_RATE_LIMIT_LOGIN_IP": "200",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "200",
            "AUTH_RATE_LIMIT_MFA_USER": "200",
            "CORS_ALLOW_ORIGINS": "http://localhost:5173",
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
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    uid = ObjectId()
    uid_str = str(uid)
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Nimal",
            "last_name": "Perera",
            "email": "singleuse@iws.lk",
            "normalized_email": "singleuse@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password("SingleUseStrong!2026"),
            "password_scheme": "argon2id",
            "mfa_enabled": False,
        }
    )
    totp_svc = TotpService(cfg.MFA_ENCRYPTION_KEY)
    enc, bundle = totp_svc.generate_provisioning(user_id=uid_str, email="singleuse@iws.lk")
    recovery = generate_recovery_code_set(user_id=uid_str, pepper=cfg.OTP_PEPPER, count=4)
    MongoMfaRepository(db).activate_totp(
        uid_str,
        encrypted_envelope=enc,
        first_used_slot=1,
        recovery_hashes=list(recovery.digests),
        now=datetime.now(timezone.utc),
    )
    MongoPasskeyRepository(db).create_credential(
        PasskeyCredentialEntity(
            credential_id="cred-single-use-1",
            user_id=uid_str,
            public_key_b64="cHVibGljLWtleQ",
            sign_count=0,
            created_at=datetime.now(timezone.utc),
        )
    )
    return db, cfg, TestClient(create_app(custom_settings=cfg)), bundle.manual_entry, list(recovery.plaintext_codes)


def test_mfa_challenge_token_is_strictly_single_use_across_methods(monkeypatch):
    _, _, client, secret_b32, recovery_codes = _build_env(monkeypatch)
    login = client.post(
        "/auth/login",
        json={"email": "singleuse@iws.lk", "password": "SingleUseStrong!2026"},
    )
    assert login.status_code == 200
    mfa_token = login.json()["mfa_token"]

    # First verification consumes challenge JTI via TOTP
    code = pyotp.TOTP(secret_b32).at(datetime.now(timezone.utc))
    ok = client.post("/auth/mfa/verify", json={"mfa_token": mfa_token, "code": code})
    assert ok.status_code == 200

    # Replaying the exact same mfa_token with an unused recovery code OR passkey options MUST fail
    replay_rec = client.post(
        "/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": recovery_codes[0], "method": "recovery"},
    )
    assert replay_rec.status_code == 401

    replay_pk = client.post("/auth/passkeys/login/options", json={"mfa_token": mfa_token})
    assert replay_pk.status_code == 401


def test_mfa_challenge_exhausts_after_five_failed_attempts(monkeypatch):
    _, _, client, secret_b32, _ = _build_env(monkeypatch)
    login = client.post(
        "/auth/login",
        json={"email": "singleuse@iws.lk", "password": "SingleUseStrong!2026"},
    )
    assert login.status_code == 200
    mfa_token = login.json()["mfa_token"]

    for _ in range(5):
        bad = client.post("/auth/mfa/verify", json={"mfa_token": mfa_token, "code": "000000"})
        assert bad.status_code == 401

    # Even a valid TOTP code on a future slot must fail once max attempts are exhausted
    valid_code = pyotp.TOTP(secret_b32).at(datetime.now(timezone.utc) + timedelta(seconds=30))
    blocked = client.post("/auth/mfa/verify", json={"mfa_token": mfa_token, "code": valid_code})
    assert blocked.status_code == 401
