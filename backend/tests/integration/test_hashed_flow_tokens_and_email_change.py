"""Integration & security tests for Task 031 hashed flow tokens and email change verification."""

import re

import mongomock
from app import database as app_db
from app.config import settings
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_user(db, *, email: str, role: str = "CLIENT", admin_role: str | None = None) -> ObjectId:
    uid = ObjectId()
    doc = {
        "_id": uid,
        "first_name": "Kasun",
        "last_name": "Bandara",
        "email": email,
        "normalized_email": email,
        "password": hash_password("FlowStrong!2026"),
        "password_scheme": "argon2id",
        "role": role,
        "status": "Active",
        "email_verified": True,
    }
    if admin_role:
        doc["admin_role"] = admin_role
    db["users"].insert_one(doc)
    return uid


def test_magic_link_and_reset_tokens_are_hmac_hashed_and_purpose_isolated(monkeypatch):
    db = mongomock.MongoClient().db
    _seed_user(db, email="magic-reset@iws.lk")
    captured_links: list[str] = []

    def fake_send_email(to_email, subject, body, html_body=None, raise_on_error=True, **kwargs):
        match = re.search(r"token=([A-Za-z0-9\-_]+)", body)
        if match:
            captured_links.append(match.group(1))
        return True

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "send_email", fake_send_email)

    client = TestClient(app)

    # 1) Magic link: plaintext token never in DB, cannot be used on reset-password
    assert client.post("/auth/send-magic-link", json={"email": "magic-reset@iws.lk"}).status_code == 200
    assert len(captured_links) == 1
    magic_raw = captured_links[0]
    assert db["tokens"].count_documents({}) == 0
    magic_row = db["auth_tokens"].find_one({"purpose": "magic_login"})
    assert magic_row is not None
    assert magic_raw not in str(magic_row)

    # Cross-flow substitution fails
    wrong_flow = client.post(
        "/auth/reset-password",
        json={"token": magic_raw, "password": "NewResetPassword!2026"},
    )
    assert wrong_flow.status_code == 400

    # Valid single-use magic login succeeds; second replay fails
    ok_magic = client.post("/auth/verify-magic-link", json={"token": magic_raw})
    assert ok_magic.status_code == 200
    assert ok_magic.json()["session_id"]
    assert client.post("/auth/verify-magic-link", json={"token": magic_raw}).status_code == 400

    # 2) Forgot/reset password: hashed, cannot be used on magic-login, updates to Argon2id
    assert client.post("/auth/forgot-password", json={"email": "magic-reset@iws.lk"}).status_code == 200
    assert len(captured_links) == 2
    reset_raw = captured_links[1]
    assert client.post("/auth/verify-magic-link", json={"token": reset_raw}).status_code == 400

    ok_reset = client.post(
        "/auth/reset-password",
        json={"token": reset_raw, "password": "UpdatedResetPass!2026"},
    )
    assert ok_reset.status_code == 200
    assert (
        client.post(
            "/auth/reset-password",
            json={"token": reset_raw, "password": "AnotherResetPass!2026"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/auth/login",
            json={"email": "magic-reset@iws.lk", "password": "UpdatedResetPass!2026"},
        ).status_code
        == 200
    )


def test_admin_invite_uses_hashed_auth_tokens_and_single_use_activation(monkeypatch):
    db = mongomock.MongoClient().db
    _seed_user(db, email="super@iws.lk", role="ADMIN", admin_role="SUPER_ADMIN")
    invite_tokens: list[str] = []

    def fake_send_email(to_email, subject, body, html_body=None, raise_on_error=True, **kwargs):
        match = re.search(r"token=([A-Za-z0-9\-_]+)", body)
        if match:
            invite_tokens.append(match.group(1))
        return True

    monkeypatch.setattr(admin_routes, "users_collection", db["users"])
    monkeypatch.setattr(admin_routes, "audit_collection", db["audit_log"])
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])
    monkeypatch.setattr("app.utils.helpers.send_email", fake_send_email)

    client = TestClient(app)
    super_login = client.post(
        "/auth/admin/login",
        json={"email": "super@iws.lk", "password": "FlowStrong!2026"},
    )
    assert super_login.status_code == 200
    super_tok = super_login.json()["access_token"]
    super_csrf = client.cookies.get(settings.cookies.csrf_cookie_name)

    inv = client.post(
        "/admin/invite",
        json={
            "email": "new-admin@iws.lk",
            "first_name": "Asha",
            "last_name": "N",
            "admin_role": "SUPPORT_ADMIN",
        },
        headers={"Authorization": f"Bearer {super_tok}", "X-CSRF-Token": super_csrf},
    )
    assert inv.status_code == 200
    assert len(invite_tokens) == 1
    raw_invite = invite_tokens[0]
    row = db["auth_tokens"].find_one({"purpose": "admin_invite"})
    assert row is not None and raw_invite not in str(row)

    accept_client = TestClient(app)
    accept = accept_client.post(
        "/auth/admin/accept-invite",
        json={"token": raw_invite, "password": "InvitedAdmin!2026"},
    )
    assert accept.status_code == 200
    # Replay rejected
    assert (
        accept_client.post(
            "/auth/admin/accept-invite",
            json={"token": raw_invite, "password": "InvitedAdmin!2026"},
        ).status_code
        == 400
    )
    invited_doc = db["users"].find_one({"email": "new-admin@iws.lk"})
    assert invited_doc["status"] == "Active"
    assert invited_doc["password_scheme"] == "argon2id"


def test_authenticated_email_change_destination_and_owner_bound(monkeypatch):
    db = mongomock.MongoClient().db
    _seed_user(db, email="old@iws.lk")
    _seed_user(db, email="other-person@iws.lk")
    _seed_user(db, email="taken@iws.lk")
    sent_codes: dict[str, str] = {}

    def fake_send_email(to_email, subject, body, html_body=None, raise_on_error=True, **kwargs):
        match = re.search(r"\b(\d{6})\b", body)
        if match:
            sent_codes[to_email] = match.group(1)
        return True

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "send_email", fake_send_email)

    c_owner = TestClient(app)
    c_other = TestClient(app)
    owner_login = c_owner.post(
        "/auth/login",
        json={"email": "old@iws.lk", "password": "FlowStrong!2026"},
    )
    owner_tok = owner_login.json()["access_token"]
    owner_csrf = owner_login.cookies.get(settings.cookies.csrf_cookie_name)

    other_login = c_other.post(
        "/auth/login",
        json={"email": "other-person@iws.lk", "password": "FlowStrong!2026"},
    )
    other_tok = other_login.json()["access_token"]
    other_csrf = other_login.cookies.get(settings.cookies.csrf_cookie_name)

    assert (
        c_owner.post(
            "/auth/request-email-change",
            json={"new_email": "fresh@iws.lk", "current_password": "wrong"},
            headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
        ).status_code
        == 401
    )
    assert (
        c_owner.post(
            "/auth/request-email-change",
            json={"new_email": "taken@iws.lk", "current_password": "FlowStrong!2026"},
            headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
        ).status_code
        == 409
    )

    req = c_owner.post(
        "/api/v1/auth/request-email-change",
        json={"new_email": "Fresh.Address@IWS.LK", "current_password": "FlowStrong!2026"},
        headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
    )
    assert req.status_code == 200
    otp = sent_codes["fresh.address@iws.lk"]

    # Wrong destination cannot redeem OTP
    assert (
        c_owner.post(
            "/auth/confirm-email-change",
            json={"new_email": "wrong-target@iws.lk", "otp": otp},
            headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
        ).status_code
        == 400
    )
    # Different authenticated user cannot redeem owner's OTP
    assert (
        c_other.post(
            "/auth/confirm-email-change",
            json={"new_email": "fresh.address@iws.lk", "otp": otp},
            headers={"Authorization": f"Bearer {other_tok}", "X-CSRF-Token": other_csrf},
        ).status_code
        == 400
    )

    # Valid confirmation updates email atomically and blocks OTP replay
    ok = c_owner.post(
        "/api/v1/auth/confirm-email-change",
        json={"new_email": "fresh.address@iws.lk", "otp": otp},
        headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
    )
    assert ok.status_code == 200
    assert db["users"].find_one({"normalized_email": "fresh.address@iws.lk"}) is not None
    assert (
        c_owner.post(
            "/auth/confirm-email-change",
            json={"new_email": "fresh.address@iws.lk", "otp": otp},
            headers={"Authorization": f"Bearer {owner_tok}", "X-CSRF-Token": owner_csrf},
        ).status_code
        == 400
    )
