"""Integration and security tests for Task 026 logout and logout-all endpoints."""

from datetime import datetime, timedelta, timezone

import jwt
import mongomock
from app.config import settings
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_user(monkeypatch, *, email: str = "logout@iws.lk"):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Dinuka",
            "last_name": "Fernando",
            "email": email,
            "password": hash_password("LogoutStrong!2026"),
            "password_scheme": "argon2id",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    return db, uid


def test_cookie_logout_enforces_csrf_revokes_session_and_handles_expired_access(monkeypatch):
    db, _ = _seed_user(monkeypatch)
    client = TestClient(app)

    # Idempotent empty logout returns 200 and clears cookies
    empty_out = client.post("/auth/logout")
    assert empty_out.status_code == 200
    assert empty_out.json()["revoked"] is False

    login = client.post(
        "/auth/login",
        json={"email": "logout@iws.lk", "password": "LogoutStrong!2026"},
    )
    assert login.status_code == 200
    sid = login.json()["session_id"]
    raw_refresh = login.cookies.get(settings.cookies.refresh_cookie_name)
    csrf_val = login.cookies.get(settings.cookies.csrf_cookie_name)
    access_jwt = login.json()["access_token"]

    # Cookie logout without CSRF header rejected -> 403
    assert client.post("/auth/logout").status_code == 403

    # Even if iws_access expired, valid iws_refresh + X-CSRF-Token still revokes session cleanly
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    expired_jwt = jwt.encode(
        {
            "sub": login.json()["user"]["id"],
            "email": "logout@iws.lk",
            "role": "CLIENT",
            "sid": sid,
            "iss": settings.JWT_ISSUER,
            "aud": settings.JWT_AUDIENCE,
            "jti": "expired-jti",
            "token_use": "access",
            "iat": past - timedelta(minutes=15),
            "nbf": past - timedelta(minutes=15),
            "exp": past,
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
        headers={"kid": settings.JWT_KEY_ID},
    )
    client.cookies.set(settings.cookies.access_cookie_name, expired_jwt)

    logout_res = client.post("/auth/logout", headers={"X-CSRF-Token": csrf_val})
    assert logout_res.status_code == 200
    assert logout_res.json()["revoked"] is True

    set_cookies = [h.lower() for h in logout_res.headers.get_list("set-cookie")]
    assert any(
        h.startswith(f"{settings.cookies.refresh_cookie_name}=") and "max-age=0" in h
        for h in set_cookies
    )
    assert any(
        h.startswith(f"{settings.cookies.access_cookie_name}=") and "max-age=0" in h
        for h in set_cookies
    )

    sess_doc = db["auth_sessions"].find_one({"session_id": sid})
    assert sess_doc["status"] == "revoked"
    assert sess_doc["revocation_reason"] == "logout"

    # Both /auth/me and replaying the revoked refresh credential with CSRF are rejected (401)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {access_jwt}"}).status_code == 401
    replay = TestClient(app)
    replay.cookies.set(settings.cookies.refresh_cookie_name, raw_refresh)
    replay.cookies.set(settings.cookies.csrf_cookie_name, csrf_val)
    assert replay.post("/auth/refresh", headers={"X-CSRF-Token": csrf_val}).status_code == 401


def test_bearer_logout_and_logout_all_across_devices(monkeypatch):
    db, uid = _seed_user(monkeypatch, email="multi@iws.lk")
    c1 = TestClient(app)
    c2 = TestClient(app)

    l1 = c1.post("/auth/login", json={"email": "multi@iws.lk", "password": "LogoutStrong!2026"})
    l2 = c2.post("/auth/login", json={"email": "multi@iws.lk", "password": "LogoutStrong!2026"})
    sid1, tok1 = l1.json()["session_id"], l1.json()["access_token"]
    sid2, tok2 = l2.json()["session_id"], l2.json()["access_token"]

    # Pure Bearer logout (no cookies) via /api/v1/auth/logout revokes only sid1
    bearer_out = TestClient(app).post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert bearer_out.status_code == 200
    assert bearer_out.json()["revoked"] is True
    assert db["auth_sessions"].find_one({"session_id": sid1})["status"] == "revoked"
    assert db["auth_sessions"].find_one({"session_id": sid2})["status"] == "active"

    # Log in device 3, then logout-all?keep_current=true keeps only device 3 active
    c3 = TestClient(app)
    l3 = c3.post("/auth/login", json={"email": "multi@iws.lk", "password": "LogoutStrong!2026"})
    sid3, tok3 = l3.json()["session_id"], l3.json()["access_token"]
    csrf3 = c3.cookies.get(settings.cookies.csrf_cookie_name)

    keep_out = c3.post(
        "/api/v1/auth/logout-all?keep_current=true",
        headers={"X-CSRF-Token": csrf3},
    )
    assert keep_out.status_code == 200
    assert keep_out.json()["kept_current"] is True
    assert keep_out.json()["revoked_count"] == 1
    assert db["auth_sessions"].find_one({"session_id": sid2})["status"] == "revoked"
    assert db["auth_sessions"].find_one({"session_id": sid3})["status"] == "active"
    assert c3.get("/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 401
    assert c3.get("/auth/me", headers={"Authorization": f"Bearer {tok3}"}).status_code == 200

    # Full logout-all revokes device 3 too, sets watermark, and clears cookies
    full_out = c3.post("/auth/logout-all", headers={"X-CSRF-Token": csrf3})
    assert full_out.status_code == 200
    assert full_out.json()["kept_current"] is False
    assert full_out.json()["revoked_count"] == 1
    assert db["auth_sessions"].find_one({"session_id": sid3})["status"] == "revoked"
    assert db["users"].find_one({"_id": uid})["tokens_valid_after"] is not None
    assert c3.get("/auth/me", headers={"Authorization": f"Bearer {tok3}"}).status_code == 401
