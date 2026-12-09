"""Integration and security tests for Task 025 single-use refresh token rotation endpoints."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.config import settings
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_verified_user(monkeypatch, *, email: str = "refresh@iws.lk", role: str = "CLIENT"):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Sahan",
            "last_name": "Perera",
            "email": email,
            "password": hash_password("RefreshStrong!2026"),
            "password_scheme": "argon2id",
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    return db, uid


def test_refresh_requires_csrf_rotates_single_use_and_supports_v1_alias(monkeypatch):
    db, _ = _seed_verified_user(monkeypatch)
    client = TestClient(app)

    login = client.post(
        "/auth/login",
        json={"email": "refresh@iws.lk", "password": "RefreshStrong!2026"},
    )
    assert login.status_code == 200
    sid = login.json()["session_id"]
    first_refresh_cookie = client.cookies.get(settings.cookies.refresh_cookie_name)
    first_csrf = client.cookies.get(settings.cookies.csrf_cookie_name)
    assert first_refresh_cookie and first_csrf

    # Missing CSRF header with refresh cookie attached -> 403
    no_csrf = client.post("/auth/refresh")
    assert no_csrf.status_code == 403

    # Valid /auth/refresh rotates digest, generation, and cookies (never exposes refresh in JSON)
    rot1 = client.post("/auth/refresh", headers={"X-CSRF-Token": first_csrf})
    assert rot1.status_code == 200
    rot1_body = rot1.json()
    assert rot1_body["session_id"] == sid
    assert rot1_body["token_type"] == "bearer"
    assert first_refresh_cookie not in rot1.text
    second_refresh_cookie = client.cookies.get(settings.cookies.refresh_cookie_name)
    second_csrf = client.cookies.get(settings.cookies.csrf_cookie_name)
    assert second_refresh_cookie and second_refresh_cookie != first_refresh_cookie
    assert second_refresh_cookie not in rot1.text
    assert second_csrf and second_csrf != first_csrf

    sess_doc = db["auth_sessions"].find_one({"session_id": sid})
    assert sess_doc["rotation_generation"] == 2
    assert sess_doc["status"] == "active"

    # Versioned /api/v1/auth/refresh also works identically
    rot2 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": second_csrf})
    assert rot2.status_code == 200
    v1_token = rot2.json()["access_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {v1_token}"}).status_code == 200


def test_refresh_grace_replay_then_reuse_detection_revokes_family_and_clears_cookies(monkeypatch):
    db, _ = _seed_verified_user(monkeypatch, email="reuse@iws.lk")
    client = TestClient(app)

    login = client.post(
        "/auth/login",
        json={"email": "reuse@iws.lk", "password": "RefreshStrong!2026"},
    )
    sid = login.json()["session_id"]
    stale_refresh = login.cookies.get(settings.cookies.refresh_cookie_name)
    csrf_1 = login.cookies.get(settings.cookies.csrf_cookie_name)

    rot1 = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert rot1.status_code == 200
    access_after_rot1 = rot1.json()["access_token"]

    # Immediate concurrent tab replay inside grace window succeeds without issuing new refresh cookie
    grace_client = TestClient(app)
    grace_client.cookies.set(settings.cookies.refresh_cookie_name, stale_refresh)
    grace_client.cookies.set(settings.cookies.csrf_cookie_name, csrf_1)
    grace_res = grace_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert grace_res.status_code == 200
    assert grace_res.json()["access_token"]
    grace_set_cookies = [h.lower() for h in grace_res.headers.get_list("set-cookie")]
    assert not any(h.startswith(f"{settings.cookies.refresh_cookie_name}=") for h in grace_set_cookies)

    # Simulate expiry of the previous-digest grace window, then replay stale token again -> reuse detected!
    db["auth_sessions"].update_one(
        {"session_id": sid},
        {"$set": {"previous_digest_grace_until": datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)}},
    )
    reuse_res = grace_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert reuse_res.status_code == 401
    assert "reuse" in reuse_res.json()["detail"].lower()

    cleared_headers = [h.lower() for h in reuse_res.headers.get_list("set-cookie")]
    assert any(
        h.startswith(f"{settings.cookies.refresh_cookie_name}=") and "max-age=0" in h
        for h in cleared_headers
    )
    assert any(
        h.startswith(f"{settings.cookies.access_cookie_name}=") and "max-age=0" in h
        for h in cleared_headers
    )

    sess_doc = db["auth_sessions"].find_one({"session_id": sid})
    assert sess_doc["status"] == "compromised"
    assert sess_doc["revocation_reason"] == "reuse_detected"

    # Existing access token bound to compromised session immediately fails /auth/me
    assert (
        client.get("/auth/me", headers={"Authorization": f"Bearer {access_after_rot1}"}).status_code == 401
    )


def test_refresh_missing_cookie_and_suspended_account_clear_cookies(monkeypatch):
    db, uid = _seed_verified_user(monkeypatch, email="suspended-refresh@iws.lk")
    client = TestClient(app)

    no_cookie = client.post("/auth/refresh")
    assert no_cookie.status_code == 401
    cleared = [h.lower() for h in no_cookie.headers.get_list("set-cookie")]
    assert any(
        h.startswith(f"{settings.cookies.refresh_cookie_name}=") and "max-age=0" in h
        for h in cleared
    )

    login = client.post(
        "/auth/login",
        json={"email": "suspended-refresh@iws.lk", "password": "RefreshStrong!2026"},
    )
    assert login.status_code == 200
    csrf_val = login.cookies.get(settings.cookies.csrf_cookie_name)
    sid = login.json()["session_id"]

    db["users"].update_one({"_id": uid}, {"$set": {"status": "Suspended"}})
    susp_res = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf_val})
    assert susp_res.status_code == 403
    assert db["auth_sessions"].find_one({"session_id": sid})["status"] == "revoked"
