"""Integration tests for Task 047 WebAuthn passkey registration, management, and security guards."""

import base64
import hashlib
import json
import os
import struct
from typing import Tuple

import cbor2
import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.security import security_alerts
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _synthesize_es256_registration_response(
    *,
    challenge_b64: str,
    rp_id: str,
    origin: str,
    credential_id: bytes | None = None,
    flags: int = 0x45 | 0x08 | 0x10,  # UP | UV | AT | BE | BS
    sign_count: int = 0,
) -> Tuple[dict, ec.EllipticCurvePrivateKey, bytes]:
    """Build a valid CTAP2/FIDO2 WebAuthn registration credential using ES256 + 'none' attestation."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_nums = priv.public_key().public_numbers()
    cose_key = cbor2.dumps(
        {
            1: 2,  # kty: EC2
            3: -7,  # alg: ES256
            -1: 1,  # crv: P-256
            -2: pub_nums.x.to_bytes(32, "big"),
            -3: pub_nums.y.to_bytes(32, "big"),
        }
    )
    cred_id = credential_id or os.urandom(32)
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    aaguid = b"\x00" * 16
    auth_data = (
        rp_hash
        + bytes([flags])
        + struct.pack(">I", sign_count)
        + aaguid
        + struct.pack(">H", len(cred_id))
        + cred_id
        + cose_key
    )
    attestation_obj = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
    client_data = json.dumps(
        {
            "type": "webauthn.create",
            "challenge": challenge_b64,
            "origin": origin,
            "crossOrigin": False,
        }
    ).encode("utf-8")

    cred_id_b64 = _b64u(cred_id)
    payload = {
        "id": cred_id_b64,
        "rawId": cred_id_b64,
        "type": "public-key",
        "response": {
            "clientDataJSON": _b64u(client_data),
            "attestationObject": _b64u(attestation_obj),
            "transports": ["internal", "hybrid"],
        },
    }
    return payload, priv, cred_id


def _build_settings() -> EnterpriseSettings:
    return EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
            "OTP_PEPPER": "passkey-registration-test-pepper-value",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
            "WEBAUTHN_RP_ID": "localhost",
            "WEBAUTHN_RP_NAME": "IWS.LK",
            "AUTH_RATE_LIMIT_PASSKEY_IP": "100",
            "AUTH_RATE_LIMIT_MFA_USER": "100",
        }
    )


@pytest.fixture
def passkey_reg_env(monkeypatch):
    db = mongomock.MongoClient()["iws_lk_passkey_reg_test"]
    cfg = _build_settings()

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    return db, cfg, create_app(custom_settings=cfg)


def test_real_webauthn_registration_flow_origin_guard_and_sole_factor_protection(passkey_reg_env):
    db, cfg, app = passkey_reg_env
    uid_a = ObjectId()
    uid_b = ObjectId()
    pw = "PasskeyRegStrong!2026"
    db["users"].insert_one(
        {
            "_id": uid_a,
            "first_name": "Tharindu",
            "last_name": "Perera",
            "email": "tharindu@iws.lk",
            "normalized_email": "tharindu@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
        }
    )
    db["users"].insert_one(
        {
            "_id": uid_b,
            "first_name": "Other",
            "last_name": "User",
            "email": "other-passkey@iws.lk",
            "normalized_email": "other-passkey@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password(pw),
            "password_scheme": "argon2id",
        }
    )

    client_a = TestClient(app)
    assert client_a.post("/auth/login", json={"email": "tharindu@iws.lk", "password": pw}).status_code == 200
    headers_a = {
        "X-CSRF-Token": client_a.cookies.get(cfg.cookies.csrf_cookie_name),
        "Origin": "http://localhost:5173",
    }

    opts_res = client_a.post(
        "/api/v1/auth/passkeys/register/options",
        json={"device_name": "Pixel 9 Passkey"},
        headers=headers_a,
    )
    assert opts_res.status_code == 200
    opts_body = opts_res.json()
    challenge_token = opts_body["challenge_token"]
    challenge_b64 = opts_body["options"]["challenge"]

    # Wrong origin attestation fails cryptographic origin check cleanly -> 400
    evil_cred, _, _ = _synthesize_es256_registration_response(
        challenge_b64=challenge_b64,
        rp_id="localhost",
        origin="https://evil.example",
    )
    # Note: challenge_token is single-use, so obtain fresh challenge after testing rejection
    bad_verify = client_a.post(
        "/auth/passkeys/register/verify",
        json={"challenge_token": challenge_token, "credential": evil_cred},
        headers=headers_a,
    )
    assert bad_verify.status_code == 400

    # Valid challenge cannot be replayed twice
    good_cred, _, raw_cred_id = _synthesize_es256_registration_response(
        challenge_b64=challenge_b64,
        rp_id="localhost",
        origin="http://localhost:5173",
    )
    replay_verify = client_a.post(
        "/auth/passkeys/register/verify",
        json={"challenge_token": challenge_token, "credential": good_cred},
        headers=headers_a,
    )
    assert replay_verify.status_code == 400

    # Fresh registration succeeds cleanly via real webauthn.verify_registration_response
    opts2 = client_a.post(
        "/auth/passkeys/register/options",
        json={"device_name": "Pixel 9 Passkey"},
        headers=headers_a,
    ).json()
    valid_cred, _, _ = _synthesize_es256_registration_response(
        challenge_b64=opts2["options"]["challenge"],
        rp_id="localhost",
        origin="http://localhost:5173",
        credential_id=raw_cred_id,
    )
    verified = client_a.post(
        "/api/v1/auth/passkeys/register/verify",
        json={"challenge_token": opts2["challenge_token"], "credential": valid_cred},
        headers=headers_a,
    )
    assert verified.status_code == 200
    v_body = verified.json()
    assert v_body["passkey"]["device_name"] == "Pixel 9 Passkey"
    assert v_body["passkey"]["backup_eligible"] is True
    assert v_body["passkey"]["backup_state"] is True
    cred_id_str = v_body["passkey"]["credential_id"]

    listed = client_a.get("/auth/passkeys")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert "public_key_b64" not in listed.json()["passkeys"][0]

    # User B cannot delete User A's passkey -> 404
    client_b = TestClient(app)
    assert client_b.post("/auth/login", json={"email": "other-passkey@iws.lk", "password": pw}).status_code == 200
    headers_b = {
        "X-CSRF-Token": client_b.cookies.get(cfg.cookies.csrf_cookie_name),
        "Origin": "http://localhost:5173",
    }
    assert client_b.delete(f"/auth/passkeys/{cred_id_str}", headers=headers_b).status_code == 404

    # Removing sole passkey when user has no password and no Google link must block -> 400
    db["users"].update_one({"_id": uid_a}, {"$unset": {"password": 1}})
    blocked_del = client_a.delete(f"/auth/passkeys/{cred_id_str}", headers=headers_a)
    assert blocked_del.status_code == 400
    assert "only sign-in method" in blocked_del.json()["detail"].lower()

    # Restore password and delete cleanly
    db["users"].update_one({"_id": uid_a}, {"$set": {"password": hash_password(pw)}})
    ok_del = client_a.delete(f"/api/v1/auth/passkeys/{cred_id_str}", headers=headers_a)
    assert ok_del.status_code == 200
    assert client_a.get("/auth/passkeys").json()["total"] == 0

    audit_types = [r["event_type"] for r in db["auth_audit_logs"].find({"user_id": str(uid_a)})]
    assert "passkey_registered" in audit_types
    assert "passkey_removed" in audit_types
