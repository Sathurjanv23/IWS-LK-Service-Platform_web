"""Integration & security tests for /auth/me/permissions and /admin/authz/* APIs (Task 018)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "authz-routes-test-secret-key-at-least-64-characters-long-here",
            "OTP_PEPPER": "authz-routes-otp-pepper-for-testing",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )

    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _insert_user(db, *, email: str, role: str, admin_role: str | None = None, status: str = "Active") -> str:
    uid = ObjectId()
    doc = {
        "_id": uid,
        "first_name": role.title(),
        "last_name": "User",
        "email": email,
        "role": role,
        "status": status,
        "email_verified": True,
    }
    if admin_role is not None:
        doc["admin_role"] = admin_role
    db["users"].insert_one(doc)
    return str(uid)


def _token(
    cfg: EnterpriseSettings,
    uid: str,
    email: str,
    role: str,
    *,
    age_minutes: int = 0,
    expires_minutes: int = 15,
) -> str:
    now = datetime.now(timezone.utc) - timedelta(minutes=age_minutes)
    return AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email=email,
        role=role,
        expires_minutes=expires_minutes,
        now=now,
    )


def test_me_permissions_and_v1_parity(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    biz_id = _insert_user(db, email="biz@iws.lk", role="BUSINESS")
    biz_tok = _token(cfg, biz_id, "biz@iws.lk", "BUSINESS")

    assert client.get("/auth/me/permissions").status_code == 401
    assert client.get("/api/v1/auth/me/permissions").status_code == 401

    headers = {"Authorization": f"Bearer {biz_tok}"}
    res_legacy = client.get("/auth/me/permissions", headers=headers)
    res_v1 = client.get("/api/v1/auth/me/permissions", headers=headers)
    assert res_legacy.status_code == 200
    assert res_v1.status_code == 200
    body = res_legacy.json()
    assert body == res_v1.json()
    assert body["roles"] == ["BUSINESS"]
    assert "task:create" in body["permissions"]
    assert body["is_admin"] is False


def test_admin_authz_grant_revoke_stepup_and_safety_guards(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    super_id = _insert_user(
        db,
        email="super@iws.lk",
        role="ADMIN",
        admin_role="SUPER_ADMIN",
    )
    ops_id = _insert_user(
        db,
        email="ops@iws.lk",
        role="ADMIN",
        admin_role="ADMIN",
    )
    ver_id = _insert_user(
        db,
        email="ver@iws.lk",
        role="ADMIN",
        admin_role="VERIFICATION_ADMIN",
    )
    worker_id = _insert_user(db, email="worker@iws.lk", role="WORKER")

    super_fresh = _token(cfg, super_id, "super@iws.lk", "ADMIN", age_minutes=0)
    super_stale = _token(cfg, super_id, "super@iws.lk", "ADMIN", age_minutes=25, expires_minutes=60)
    ops_tok = _token(cfg, ops_id, "ops@iws.lk", "ADMIN")
    ver_tok = _token(cfg, ver_id, "ver@iws.lk", "ADMIN")
    worker_tok = _token(cfg, worker_id, "worker@iws.lk", "WORKER")

    # Non-admins and verification sub-admin blocked from policy catalog (403)
    assert client.get("/admin/authz/catalog", headers={"Authorization": f"Bearer {worker_tok}"}).status_code == 403
    assert client.get("/admin/authz/catalog", headers={"Authorization": f"Bearer {ver_tok}"}).status_code == 403

    # Operations ADMIN can read catalog, inspect user, but cannot grant without AUTHZ_POLICY_GRANT
    assert client.get("/admin/authz/catalog", headers={"Authorization": f"Bearer {ops_tok}"}).status_code == 200
    assert (
        client.get(
            f"/admin/authz/users/{worker_id}",
            headers={"Authorization": f"Bearer {ops_tok}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/admin/authz/grants",
            headers={"Authorization": f"Bearer {ops_tok}"},
            json={"user_id": worker_id, "role_id": "SUPPORT_ADMIN", "reason": "Try escalate"},
        ).status_code
        == 403
    )

    # Stale SUPER_ADMIN session blocked by require_recent_auth (403)
    assert (
        client.post(
            "/admin/authz/grants",
            headers={"Authorization": f"Bearer {super_stale}"},
            json={"user_id": worker_id, "role_id": "SUPPORT_ADMIN", "reason": "Support rotation"},
        ).status_code
        == 403
    )

    # Self-grant blocked even for fresh SUPER_ADMIN (403)
    assert (
        client.post(
            "/admin/authz/grants",
            headers={"Authorization": f"Bearer {super_fresh}"},
            json={"user_id": super_id, "role_id": "ADMIN", "reason": "Self edit"},
        ).status_code
        == 403
    )

    # Fresh SUPER_ADMIN succeeds creating scoped/platform grant (201) and bumps policy_version
    created = client.post(
        "/admin/authz/grants",
        headers={"Authorization": f"Bearer {super_fresh}"},
        json={
            "user_id": worker_id,
            "effect": "allow",
            "role_id": "SUPPORT_ADMIN",
            "reason": "Weekend dispute support shift",
        },
    )
    assert created.status_code == 201
    grant_id = created.json()["grant"]["grant_id"]
    assert created.json()["policy_version"] == 2

    # Worker immediately sees new effective role & permissions via /auth/me/permissions
    me_after = client.get("/auth/me/permissions", headers={"Authorization": f"Bearer {worker_tok}"}).json()
    assert "SUPPORT_ADMIN" in me_after["roles"]
    assert "dispute:manage" in me_after["permissions"]

    # Audit log separates governance mutations: VERIFICATION_ADMIN sees only denials, SUPER_ADMIN sees mutations too
    audit_ver = client.get("/admin/authz/audit", headers={"Authorization": f"Bearer {ver_tok}"})
    assert audit_ver.status_code == 200
    assert all(item["event_type"] != "grant_created" for item in audit_ver.json()["items"])

    audit_super = client.get("/api/v1/admin/authz/audit", headers={"Authorization": f"Bearer {super_fresh}"})
    assert audit_super.status_code == 200
    assert any(item["event_type"] == "grant_created" for item in audit_super.json()["items"])

    # Revoke fails if stale auth, succeeds with fresh auth
    assert (
        client.delete(
            f"/admin/authz/grants/{grant_id}",
            headers={"Authorization": f"Bearer {super_stale}"},
        ).status_code
        == 403
    )
    revoked = client.delete(
        f"/admin/authz/grants/{grant_id}?reason=Shift+completed",
        headers={"Authorization": f"Bearer {super_fresh}"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["policy_version"] == 3
