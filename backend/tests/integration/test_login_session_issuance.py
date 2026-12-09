"""Integration tests for Task 024 session-issuing login and HttpOnly cookie issuance."""

import mongomock
from app import database as app_db
from app.config import settings
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def test_login_persists_hashed_session_sets_cookies_and_binds_sid(monkeypatch):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kamal",
            "last_name": "Silva",
            "email": "kamal@iws.lk",
            "password": hash_password("StrongPass!2026"),
            "password_scheme": "argon2id",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])

    client = TestClient(app)
    res = client.post(
        "/auth/login",
        json={"email": "kamal@iws.lk", "password": "StrongPass!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0.0.0",
            "X-Forwarded-For": "203.0.113.45",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["access_token"] == body["token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert body["session_id"]

    # Cookie flags: refresh + access HttpOnly; CSRF non-HttpOnly for double-submit
    set_cookies = [h.lower() for h in res.headers.get_list("set-cookie")]
    refresh_header = next(h for h in set_cookies if h.startswith(f"{settings.cookies.refresh_cookie_name}="))
    access_header = next(h for h in set_cookies if h.startswith(f"{settings.cookies.access_cookie_name}="))
    csrf_header = next(h for h in set_cookies if h.startswith(f"{settings.cookies.csrf_cookie_name}="))
    assert "httponly" in refresh_header
    assert "httponly" in access_header
    assert "httponly" not in csrf_header

    raw_refresh = res.cookies.get(settings.cookies.refresh_cookie_name)
    assert raw_refresh

    # Persisted session uses HMAC digest, masked IP prefix, and matching sid
    sess_doc = db["auth_sessions"].find_one({"session_id": body["session_id"]})
    assert sess_doc is not None
    assert sess_doc["user_id"] == str(uid)
    assert sess_doc["status"] == "active"
    assert sess_doc["amr"] == ["pwd"]
    assert sess_doc["refresh_token_digest"]
    assert sess_doc["refresh_token_digest"] != raw_refresh
    assert raw_refresh not in str(sess_doc)
    assert sess_doc["device"]["device_label"] == "Chrome on Windows"
    assert sess_doc["device"]["ip_prefix"] == "203.0.113.0/24"

    decoded = AccessTokenService(settings.auth).verify_token(body["access_token"])
    assert decoded.session_id == body["session_id"]

    # Cookie-based auth works directly on /auth/me (without Bearer header)
    me_cookie = client.get("/auth/me")
    assert me_cookie.status_code == 200
    assert me_cookie.json()["email"] == "kamal@iws.lk"

    # Bearer header continues working identically
    me_bearer = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_bearer.status_code == 200

    # Revoking the session invalidates both Bearer and cookie access tokens
    db["auth_sessions"].update_one(
        {"session_id": body["session_id"]},
        {"$set": {"status": "revoked"}},
    )
    assert client.get("/auth/me").status_code == 401
    assert (
        client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}).status_code
        == 401
    )


def test_admin_login_issues_admin_session_and_audit_link(monkeypatch):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Nadeesha",
            "last_name": "Admin",
            "email": "secadmin@iws.lk",
            "password": hash_password("AdminStrong!2026"),
            "password_scheme": "argon2id",
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])

    client = TestClient(app)
    res = client.post(
        "/auth/admin/login",
        json={"email": "secadmin@iws.lk", "password": "AdminStrong!2026"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["admin_role"] == "SUPER_ADMIN"
    assert body["session_id"]

    decoded = AccessTokenService(settings.auth).verify_token(body["access_token"])
    assert decoded.role == "ADMIN"
    assert decoded.session_id == body["session_id"]

    audit_entry = db["audit_log"].find_one({"action": "ADMIN_LOGIN_SUCCESS", "admin_id": str(uid)})
    assert audit_entry is not None
    assert audit_entry["session_id"] == body["session_id"]
