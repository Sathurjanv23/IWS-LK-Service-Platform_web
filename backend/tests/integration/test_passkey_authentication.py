"""Integration tests for Task 048 WebAuthn passkey assertion login, MFA step-up, and rename."""

import base64
import hashlib
import json
import os
import struct
from datetime import datetime, timezone

import cbor2
import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.security import security_alerts
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _generate_cose_keypair() -> tuple[ec.EllipticCurvePrivateKey, str, bytes]:
    priv = ec.generate_private_key(ec.SECP256R1())
    nums = priv.public_key().public_numbers()
    cose = cbor2.dumps(
        {
            1: 2,
            3: -7,
            -1: 1,
            -2: nums.x.to_bytes(32, "big"),
            -3: nums.y.to_bytes(32, "big"),
        }
    )
    cred_id = os.urandom(32)
    return priv, _b64u(cose), cred_id


def _sign_es256_assertion(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    credential_id: bytes,
    challenge_b64: str,
    rp_id: str,
    origin: str,
    sign_count: int,
    user_id: str | None = None,
    flags: int = 0x05,  # UP | UV
) -> dict:
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    auth_data = rp_hash + bytes([flags]) + struct.pack(">I", sign_count)
    client_data = json.dumps(
        {
            "type": "webauthn.get",
            "challenge": challenge_b64,
            "origin": origin,
            "crossOrigin": False,
        }
    ).encode("utf-8")
    client_hash = hashlib.sha256(client_data).digest()
    signature = private_key.sign(auth_data + client_hash, ec.ECDSA(hashes.SHA256()))
    cred_id_b64 = _b64u(credential_id)
    response: dict[str, object] = {
        "clientDataJSON": _b64u(client_data),
        "authenticatorData": _b64u(auth_data),
        "signature": _b64u(signature),
    }
    if user_id is not None:
        response["userHandle"] = _b64u(user_id.encode("utf-8"))
    return {
        "id": cred_id_b64,
        "rawId": cred_id_b64,
        "type": "public-key",
        "response": response,
    }


def _build_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "passkey-login-test-pepper-value",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "WEBAUTHN_RP_ID": "localhost",
            "WEBAUTHN_RP_NAME": "IWS.LK",
            "AUTH_RATE_LIMIT_PASSKEY_IP": "100",
            "AUTH_RATE_LIMIT_MFA_USER": "100",
        }
    )


@pytest.fixture
def passkey_login_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_passkey_login_test"]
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


def _insert_passkey_record(
    db,
    *,
    user_id: str,
    cred_id: bytes,
    pub_b64: str,
    sign_count: int = 0,
    device_name: str = "YubiKey 5",
) -> PasskeyCredentialEntity:
    return MongoPasskeyRepository(db).create_credential(
        PasskeyCredentialEntity(
            credential_id=_b64u(cred_id),
            user_id=user_id,
            public_key_b64=pub_b64,
            sign_count=sign_count,
            transports=("internal", "usb"),
            device_name=device_name,
            backup_eligible=(sign_count == 0),
            backup_state=False,
            created_at=datetime.now(timezone.utc),
        )
    )


def test_discoverable_passkey_login_rename_and_counter_security(passkey_login_env):
    db, cfg, app = passkey_login_env
    uid = ObjectId()
    user_id = str(uid)
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Nadeesha",
            "last_name": "Silva",
            "email": "nadeesha@iws.lk",
            "normalized_email": "nadeesha@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password("PasskeyAuthStrong!2026"),
            "password_scheme": "argon2id",
        }
    )

    priv_sync, pub_sync, cred_sync = _generate_cose_keypair()
    saved_sync = _insert_passkey_record(
        db,
        user_id=user_id,
        cred_id=cred_sync,
        pub_b64=pub_sync,
        sign_count=0,
        device_name="Android Synced Passkey",
    )
    priv_hw, pub_hw, cred_hw = _generate_cose_keypair()
    _insert_passkey_record(
        db,
        user_id=user_id,
        cred_id=cred_hw,
        pub_b64=pub_hw,
        sign_count=5,
        device_name="Security Key",
    )

    client = TestClient(app)

    # Anti-enumeration: unknown and known emails both return empty allowCredentials on unauthenticated requests.
    probe_unknown = client.post("/auth/passkeys/login/options", json={"email": "unknown@iws.lk"})
    assert probe_unknown.status_code == 200
    assert (probe_unknown.json()["options"].get("allowCredentials") or []) == []
    probe_known = client.post("/auth/passkeys/login/options", json={"email": "nadeesha@iws.lk"})
    assert probe_known.status_code == 200
    assert (probe_known.json()["options"].get("allowCredentials") or []) == []

    # Synced passkey: 0 -> 0 sign_count succeeds repeatedly.
    for _ in range(2):
        opts_res = client.post("/api/v1/auth/passkeys/login/options", json={})
        assert opts_res.status_code == 200
        body = opts_res.json()
        assertion = _sign_es256_assertion(
            private_key=priv_sync,
            credential_id=cred_sync,
            challenge_b64=body["options"]["challenge"],
            rp_id=cfg.WEBAUTHN_RP_ID,
            origin="http://localhost:5173",
            sign_count=0,
            user_id=user_id,
        )
        verify_res = client.post(
            "/api/v1/auth/passkeys/login/verify",
            json={"challenge_token": body["challenge_token"], "credential": assertion},
            headers={"Origin": "http://localhost:5173"},
        )
        assert verify_res.status_code == 200
        vbody = verify_res.json()
        assert vbody["user"]["email"] == "nadeesha@iws.lk"
        decoded = AccessTokenService(cfg.auth).verify_token(
            vbody["access_token"],
            expected_use=TokenUse.ACCESS,
        )
        assert decoded.amr == ("webauthn",)

    # Rename passkey using newly issued authenticated session cookies.
    csrf_hdrs = {
        "X-CSRF-Token": client.cookies.get(cfg.cookies.csrf_cookie_name),
        "Origin": "http://localhost:5173",
    }
    rename_res = client.patch(
        f"/auth/passkeys/{saved_sync.credential_id}",
        json={"device_name": "Pixel 9 Renamed"},
        headers=csrf_hdrs,
    )
    assert rename_res.status_code == 200
    assert rename_res.json()["passkey"]["device_name"] == "Pixel 9 Renamed"

    # Challenge replay must fail atomically.
    opts_hw = client.post("/auth/passkeys/login/options", json={}).json()
    hw_assertion = _sign_es256_assertion(
        private_key=priv_hw,
        credential_id=cred_hw,
        challenge_b64=opts_hw["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=6,
        user_id=user_id,
    )
    ok_hw = client.post(
        "/auth/passkeys/login/verify",
        json={"challenge_token": opts_hw["challenge_token"], "credential": hw_assertion},
    )
    assert ok_hw.status_code == 200

    replay = client.post(
        "/auth/passkeys/login/verify",
        json={"challenge_token": opts_hw["challenge_token"], "credential": hw_assertion},
    )
    assert replay.status_code == 401

    # Hardware counter rollback/equal counter (6 <= 6) must fail with 401.
    opts_rb = client.post("/auth/passkeys/login/options", json={}).json()
    rollback_assertion = _sign_es256_assertion(
        private_key=priv_hw,
        credential_id=cred_hw,
        challenge_b64=opts_rb["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=6,
        user_id=user_id,
    )
    rb_res = client.post(
        "/auth/passkeys/login/verify",
        json={"challenge_token": opts_rb["challenge_token"], "credential": rollback_assertion},
    )
    assert rb_res.status_code == 401

    # Wrong origin or spoofed userHandle must fail with 401.
    opts_bad = client.post("/auth/passkeys/login/options", json={}).json()
    evil_origin = _sign_es256_assertion(
        private_key=priv_hw,
        credential_id=cred_hw,
        challenge_b64=opts_bad["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="https://evil.example",
        sign_count=7,
        user_id=user_id,
    )
    assert (
        client.post(
            "/auth/passkeys/login/verify",
            json={"challenge_token": opts_bad["challenge_token"], "credential": evil_origin},
        ).status_code
        == 401
    )

    opts_uh = client.post("/auth/passkeys/login/options", json={}).json()
    bad_handle = _sign_es256_assertion(
        private_key=priv_hw,
        credential_id=cred_hw,
        challenge_b64=opts_uh["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=7,
        user_id=str(ObjectId()),
    )
    assert (
        client.post(
            "/auth/passkeys/login/verify",
            json={"challenge_token": opts_uh["challenge_token"], "credential": bad_handle},
        ).status_code
        == 401
    )


def test_passkey_stepup_mfa_completion_and_admin_portal_boundary(passkey_login_env):
    db, cfg, app = passkey_login_env
    client_oid = ObjectId()
    admin_oid = ObjectId()
    pw = "StepUpPasskeyStrong!2026"

    envelope, _ = TotpService(cfg.MFA_ENCRYPTION_KEY).generate_provisioning(
        user_id=str(client_oid),
        email="mfa-passkey@iws.lk",
    )
    db["users"].insert_one(
        {
            "_id": client_oid,
            "first_name": "Kavinda",
            "last_name": "Fernando",
            "email": "mfa-passkey@iws.lk",
            "normalized_email": "mfa-passkey@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
            "mfa_enabled": True,
            "mfa_totp_envelope": envelope,
        }
    )
    db["users"].insert_one(
        {
            "_id": admin_oid,
            "first_name": "Admin",
            "last_name": "Ops",
            "email": "admin-passkey@iws.lk",
            "normalized_email": "admin-passkey@iws.lk",
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
            "mfa_enabled": True,
            "mfa_totp_envelope": envelope,
        }
    )

    priv_client, pub_client, cred_client = _generate_cose_keypair()
    _insert_passkey_record(
        db,
        user_id=str(client_oid),
        cred_id=cred_client,
        pub_b64=pub_client,
        sign_count=0,
    )
    priv_admin, pub_admin, cred_admin = _generate_cose_keypair()
    _insert_passkey_record(
        db,
        user_id=str(admin_oid),
        cred_id=cred_admin,
        pub_b64=pub_admin,
        sign_count=0,
    )

    client = TestClient(app)

    # 1. Password login emits partial MFA challenge with 'passkey' method available.
    login_res = client.post("/auth/login", json={"email": "mfa-passkey@iws.lk", "password": pw})
    assert login_res.status_code == 200
    lbody = login_res.json()
    assert lbody["mfa_required"] is True
    assert "passkey" in lbody["methods"]
    mfa_token = lbody["mfa_token"]

    # 2. Begin & complete step-up MFA via passkey.
    opts = client.post("/auth/passkeys/login/options", json={"mfa_token": mfa_token})
    assert opts.status_code == 200
    assert len(opts.json()["options"]["allowCredentials"]) == 1
    assertion = _sign_es256_assertion(
        private_key=priv_client,
        credential_id=cred_client,
        challenge_b64=opts.json()["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=0,
        user_id=str(client_oid),
    )
    verify = client.post(
        "/auth/passkeys/login/verify",
        json={
            "challenge_token": opts.json()["challenge_token"],
            "credential": assertion,
            "mfa_token": mfa_token,
        },
    )
    assert verify.status_code == 200
    decoded = AccessTokenService(cfg.auth).verify_token(
        verify.json()["access_token"],
        expected_use=TokenUse.ACCESS,
    )
    assert set(decoded.amr) == {"pwd", "mfa", "webauthn"}

    # 3. Standalone public passkey login must block privileged ADMIN accounts (403).
    standalone_admin_opts = client.post("/auth/passkeys/login/options", json={}).json()
    standalone_admin_assertion = _sign_es256_assertion(
        private_key=priv_admin,
        credential_id=cred_admin,
        challenge_b64=standalone_admin_opts["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=0,
        user_id=str(admin_oid),
    )
    blocked = client.post(
        "/auth/passkeys/login/verify",
        json={
            "challenge_token": standalone_admin_opts["challenge_token"],
            "credential": standalone_admin_assertion,
        },
    )
    assert blocked.status_code == 403

    # 4. Suspended user account cannot authenticate via passkey.
    db["users"].update_one({"_id": client_oid}, {"$set": {"status": "Suspended"}})
    susp_opts = client.post("/auth/passkeys/login/options", json={}).json()
    susp_assertion = _sign_es256_assertion(
        private_key=priv_client,
        credential_id=cred_client,
        challenge_b64=susp_opts["options"]["challenge"],
        rp_id=cfg.WEBAUTHN_RP_ID,
        origin="http://localhost:5173",
        sign_count=0,
        user_id=str(client_oid),
    )
    assert (
        client.post(
            "/auth/passkeys/login/verify",
            json={
                "challenge_token": susp_opts["challenge_token"],
                "credential": susp_assertion,
            },
        ).status_code
        == 403
    )
