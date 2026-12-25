"""Integration tests ensuring admin suspension immediately revokes sessions and blocks refresh."""

from datetime import datetime, timezone

import mongomock
from app import database as app_db
from app.core.settings import build_settings
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.identity.audit_domain import AuthAuditEventType
from app.modules.identity.domain import AccountStatus
from app.modules.identity.session_domain import SessionRevocationReason, SessionStatus
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient
from main import create_app


def _setup_client(monkeypatch):
    client = mongomock.MongoClient()
    db = client["iws_admin_suspend_test"]
    ensure_indexes(db)
    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_logs"])
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])
    monkeypatch.setattr(admin_routes, "audit_collection", db["audit_logs"])
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])

    cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": "s" * 64,
            "OTP_PEPPER": "p" * 64,
        }
    )
    mgr = MongoDatabaseManager(cfg.database, client_factory=lambda *a, **kw: client)
    return db, cfg, create_app(cfg, mgr, init_db_on_startup=False)


def _seed_user(db, *, email: str, role: str, admin_role: str | None = None) -> tuple[ObjectId, str]:
    raw_secret = "ValidStrongPassword#2026"
    oid = ObjectId()
    doc = {
        "_id": oid,
        "first_name": "Target",
        "last_name": "Account",
        "email": email,
        "normalized_email": email.lower(),
        "password": hash_password(raw_secret),
        "password_scheme": "argon2id",
        "role": role,
        "status": AccountStatus.ACTIVE.value,
        "email_verified": True,
        "created_at": datetime.now(timezone.utc),
    }
    if admin_role:
        doc["admin_role"] = admin_role
    db["users"].insert_one(doc)
    return oid, raw_secret


def test_suspend_user_immediately_revokes_sessions_and_watermark(monkeypatch):
    db, cfg, app_instance = _setup_client(monkeypatch)
    victim_http = TestClient(app_instance)
    admin_http = TestClient(app_instance)
    admin_id, _ = _seed_user(db, email="super@iws.lk", role="ADMIN", admin_role="ADMIN")
    user_id, user_pw = _seed_user(db, email="victim@iws.lk", role="CLIENT")

    login_res = victim_http.post("/auth/login", json={"email": "victim@iws.lk", "password": user_pw})
    assert login_res.status_code == 200
    victim_access = login_res.json()["access_token"]
    session_id = login_res.json()["session_id"]

    # Victim starts authenticated (both Bearer and HttpOnly cookie)
    assert victim_http.get("/auth/me", headers={"Authorization": f"Bearer {victim_access}"}).status_code == 200

    admin_token = AccessTokenService(cfg.auth).create_access_token(
        user_id=str(admin_id),
        email="super@iws.lk",
        role="ADMIN",
    )
    suspend_res = admin_http.put(
        f"/admin/users/{user_id}/suspend",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["message"] == "User suspended"
    assert suspend_res.json()["revoked_sessions"] >= 1

    # Session document is revoked with ACCOUNT_SUSPENDED reason and watermark set
    sess = MongoSessionRepository(db).get_by_id(session_id)
    assert sess is not None
    assert sess.status == SessionStatus.REVOKED
    assert sess.revocation_reason == SessionRevocationReason.ACCOUNT_SUSPENDED.value
    user_doc = db["users"].find_one({"_id": user_id})
    assert user_doc is not None and user_doc.get("tokens_valid_after") is not None

    # Existing access token AND cookie-based refresh immediately rejected
    assert victim_http.get("/auth/me", headers={"Authorization": f"Bearer {victim_access}"}).status_code in (401, 403)
    csrf_cookie = victim_http.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    assert (
        victim_http.post(
            "/auth/refresh",
            headers={"X-CSRF-Token": csrf_cookie},
        ).status_code
        == 401
    )

    audit_row = db["auth_audit_logs"].find_one(
        {"user_id": str(user_id), "event_type": AuthAuditEventType.SESSION_REVOKED.value}
    )
    assert audit_row is not None
    assert audit_row["metadata"]["reason"] == SessionRevocationReason.ACCOUNT_SUSPENDED.value


def test_update_admin_status_suspended_revokes_target_admin_sessions(monkeypatch):
    db, cfg, app_instance = _setup_client(monkeypatch)
    target_http = TestClient(app_instance)
    super_http = TestClient(app_instance)
    super_id, _ = _seed_user(db, email="root-admin@iws.lk", role="ADMIN", admin_role="SUPER_ADMIN")
    sub_admin_id, sub_pw = _seed_user(db, email="mod-admin@iws.lk", role="ADMIN", admin_role="MODERATOR")

    # Log sub-admin in via admin login portal to obtain active session + refresh cookie
    login_res = target_http.post("/auth/admin/login", json={"email": "mod-admin@iws.lk", "password": sub_pw})
    assert login_res.status_code == 200
    sub_session_id = login_res.json()["session_id"]

    super_token = AccessTokenService(cfg.auth).create_access_token(
        user_id=str(super_id),
        email="root-admin@iws.lk",
        role="ADMIN",
    )
    res = super_http.put(
        f"/admin/admins/{sub_admin_id}/status",
        json={"status": "Suspended"},
        headers={"Authorization": f"Bearer {super_token}"},
    )
    assert res.status_code == 200
    assert res.json()["revoked_sessions"] >= 1

    sess = MongoSessionRepository(db).get_by_id(sub_session_id)
    assert sess is not None
    assert sess.status == SessionStatus.REVOKED
    assert sess.revocation_reason == SessionRevocationReason.ACCOUNT_SUSPENDED.value
    csrf_cookie = target_http.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    assert (
        target_http.post(
            "/auth/refresh",
            headers={"X-CSRF-Token": csrf_cookie},
        ).status_code
        == 401
    )
