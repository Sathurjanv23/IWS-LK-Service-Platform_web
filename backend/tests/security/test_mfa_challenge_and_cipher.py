"""Security regression tests for Task 041 MFA dependencies, challenge isolation, and AES-GCM."""

import mongomock
import pyotp
import pytest
import segno
import webauthn
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security.aesgcm_cipher import SecretEnvelopeCipher
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.routes import auth_routes
from app.shared.errors import AuthenticationError
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "MFA_ENCRYPTION_KEY": "dedicated-mfa-encryption-master-key-for-task-041-verification",
            "MFA_CHALLENGE_EXPIRE_MINUTES": "5",
            "FRONTEND_URL": "https://app.iws.lk",
            "ALLOWED_ORIGINS": "https://app.iws.lk",
        }
    )


def test_mfa_and_webauthn_libraries_import_cleanly():
    secret = pyotp.random_base32()
    assert len(secret) >= 16
    qr = segno.make(f"otpauth://totp/IWS.LK:test?secret={secret}&issuer=IWS.LK")
    assert qr.symbol_size()[0] > 0
    assert callable(webauthn.generate_registration_options)


def test_mfa_challenge_token_is_isolated_from_access_endpoints(monkeypatch):
    cfg = _build_settings()
    assert cfg.WEBAUTHN_RP_ID == "app.iws.lk"
    assert cfg.MFA_CHALLENGE_EXPIRE_MINUTES == 5

    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "email": "mfa.user@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    jwt_svc = AccessTokenService(cfg.auth)
    mfa_tok = jwt_svc.create_mfa_challenge_token(
        str(uid),
        "mfa.user@iws.lk",
        "CLIENT",
        amr=("pwd",),
    )

    decoded_challenge = jwt_svc.verify_token(mfa_tok, expected_use=TokenUse.MFA_CHALLENGE)
    assert decoded_challenge.token_use == "mfa_challenge"
    assert decoded_challenge.session_id is None
    assert decoded_challenge.amr == ("pwd",)

    with pytest.raises(AuthenticationError, match="token type"):
        jwt_svc.verify_token(mfa_tok, expected_use=TokenUse.ACCESS)

    access_tok = jwt_svc.create_access_token(str(uid), "mfa.user@iws.lk", "CLIENT", session_id="sid-1")
    with pytest.raises(AuthenticationError, match="token type"):
        jwt_svc.verify_token(access_tok, expected_use=TokenUse.MFA_CHALLENGE)

    client = TestClient(create_app(custom_settings=cfg))
    assert client.get("/auth/sessions", headers={"Authorization": f"Bearer {mfa_tok}"}).status_code == 401
    assert client.get("/api/v1/auth/security-activity", headers={"Authorization": f"Bearer {mfa_tok}"}).status_code == 401

    client.cookies.set(cfg.cookies.access_cookie_name, mfa_tok)
    assert client.get("/auth/sessions").status_code == 401


def test_aes_gcm_cipher_binds_user_aad_and_detects_tampering():
    cfg = _build_settings()
    cipher = SecretEnvelopeCipher(cfg.MFA_ENCRYPTION_KEY)
    totp_secret = pyotp.random_base32()

    env_a = cipher.encrypt_text(totp_secret, associated_data="user-1")
    env_b = cipher.encrypt_text(totp_secret, associated_data="user-1")
    assert env_a != env_b  # Unique random 96-bit nonce per encryption
    assert totp_secret not in env_a
    assert cipher.decrypt_text(env_a, associated_data="user-1") == totp_secret

    # Cross-user transplant or tampering must fail authentication
    with pytest.raises(AuthenticationError):
        cipher.decrypt_text(env_a, associated_data="user-2")

    parts = env_a.split(".")
    flipped_head = "B" if parts[2][0] == "A" else "A"
    tampered = f"{parts[0]}.{parts[1]}.{flipped_head}{parts[2][1:]}"
    with pytest.raises(AuthenticationError):
        cipher.decrypt_text(tampered, associated_data="user-1")
