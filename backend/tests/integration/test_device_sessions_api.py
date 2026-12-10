"""Integration and security tests for Task 027 active device session listing and remote revocation."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.config import settings
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def _seed_user(db, *, email: str, password: str = "SessionStrong!2026") -> ObjectId:
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kavindu",
            "last_name": "Jayawardena",
            "email": email,
            "password": hash_password(password),
            "password_scheme": "argon2id",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    return uid


def test_list_sessions_redacts_secrets_marks_current_and_isolates_users(monkeypatch):
    db = mongomock.MongoClient().db
    _seed_user(db, email="alice@iws.lk")
    _seed_user(db, email="bob@iws.lk")
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])

    # Unauthenticated access must fail closed with 401
    assert TestClient(app).get("/auth/sessions").status_code == 401

    alice_desktop = TestClient(app)
    alice_mobile = TestClient(app)
    bob_client = TestClient(app)

    l1 = alice_desktop.post(
        "/auth/login",
        json={"email": "alice@iws.lk", "password": "SessionStrong!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/128.0.0.0",
            "X-Forwarded-For": "203.0.113.10",
        },
    )
    l2 = alice_mobile.post(
        "/auth/login",
        json={"email": "alice@iws.lk", "password": "SessionStrong!2026"},
        headers={
            "User-Agent": "Mozilla/5.0 (Android 14; Mobile) Firefox/129.0",
            "X-Forwarded-For": "198.51.100.77",
        },
    )
    l3 = bob_client.post(
        "/auth/login",
        json={"email": "bob@iws.lk", "password": "SessionStrong!2026"},
    )
    assert l1.status_code == 200 and l2.status_code == 200 and l3.status_code == 200
    sid_desktop = l1.json()["session_id"]
    sid_mobile = l2.json()["session_id"]
    sid_bob = l3.json()["session_id"]

    # Insert an already expired session for Alice to verify only active non-expired sessions appear
    past = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
    db["auth_sessions"].insert_one(
        {
            "session_id": "expired-sid-hidden",
            "user_id": l1.json()["user"]["id"],
            "token_family_id": "fam-expired",
            "refresh_token_digest": "digest-expired",
            "status": "active",
            "amr": ["pwd"],
            "device": {"user_agent": "x", "device_label": "Old Browser", "ip_prefix": "10.0.0.0/24"},
            "created_at": past - timedelta(days=15),
            "expires_at": past,
            "last_seen_at": past,
        }
    )

    res = alice_desktop.get("/api/v1/auth/sessions")
    assert res.status_code == 200
    payload = res.json()
    assert payload["total"] == 2
    by_id = {item["session_id"]: item for item in payload["sessions"]}
    assert set(by_id.keys()) == {sid_desktop, sid_mobile}
    assert sid_bob not in by_id
    assert by_id[sid_desktop]["is_current"] is True
    assert by_id[sid_mobile]["is_current"] is False
    assert by_id[sid_desktop]["device_label"] == "Chrome on Windows"
    assert by_id[sid_desktop]["ip_prefix"] == "203.0.113.0/24"
    assert by_id[sid_mobile]["device_label"] == "Firefox on Android"
    assert by_id[sid_mobile]["ip_prefix"] == "198.51.100.0/24"

    # Never expose digests, token families, or raw refresh values in session payloads
    for sensitive in (
        "refresh_token_digest",
        "previous_refresh_digest",
        "token_family_id",
        db["auth_sessions"].find_one({"session_id": sid_desktop})["refresh_token_digest"],
        db["auth_sessions"].find_one({"session_id": sid_mobile})["refresh_token_digest"],
    ):
        assert sensitive not in res.text


def test_remote_revoke_enforces_ownership_csrf_and_current_cookie_cleanup(monkeypatch):
    db = mongomock.MongoClient().db
    _seed_user(db, email="owner@iws.lk")
    _seed_user(db, email="other@iws.lk")
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])

    owner_c1 = TestClient(app)
    owner_c2 = TestClient(app)
    other_c = TestClient(app)

    l1 = owner_c1.post("/auth/login", json={"email": "owner@iws.lk", "password": "SessionStrong!2026"})
    l2 = owner_c2.post("/auth/login", json={"email": "owner@iws.lk", "password": "SessionStrong!2026"})
    l_other = other_c.post("/auth/login", json={"email": "other@iws.lk", "password": "SessionStrong!2026"})

    sid1 = l1.json()["session_id"]
    sid2 = l2.json()["session_id"]
    sid_other = l_other.json()["session_id"]
    csrf1 = owner_c1.cookies.get(settings.cookies.csrf_cookie_name)

    # Cookie DELETE without CSRF rejected -> 403
    assert owner_c1.delete(f"/auth/sessions/{sid2}").status_code == 403

    # Cross-user DELETE returns 404 and leaves other user's session active
    cross = owner_c1.delete(
        f"/api/v1/auth/sessions/{sid_other}",
        headers={"X-CSRF-Token": csrf1},
    )
    assert cross.status_code == 404
    assert db["auth_sessions"].find_one({"session_id": sid_other})["status"] == "active"

    # Remote revoke of owner's second device succeeds without clearing owner_c1 cookies
    remote_del = owner_c1.delete(
        f"/auth/sessions/{sid2}",
        headers={"X-CSRF-Token": csrf1},
    )
    assert remote_del.status_code == 200
    assert remote_del.json()["is_current"] is False
    assert db["auth_sessions"].find_one({"session_id": sid2})["status"] == "revoked"
    assert db["auth_sessions"].find_one({"session_id": sid2})["revocation_reason"] == "remote_revoke"
    assert owner_c1.get("/auth/me").status_code == 200
    assert owner_c2.get("/auth/me").status_code == 401

    # Revoking own current session succeeds and expires cookies
    self_del = owner_c1.delete(
        f"/api/v1/auth/sessions/{sid1}",
        headers={"X-CSRF-Token": csrf1},
    )
    assert self_del.status_code == 200
    assert self_del.json()["is_current"] is True
    cleared = [h.lower() for h in self_del.headers.get_list("set-cookie")]
    assert any(
        h.startswith(f"{settings.cookies.refresh_cookie_name}=") and "max-age=0" in h
        for h in cleared
    )
    assert owner_c1.get("/auth/me", headers={"Authorization": f"Bearer {l1.json()['access_token']}"}).status_code == 401
