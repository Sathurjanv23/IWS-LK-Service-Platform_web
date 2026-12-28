"""Integration tests for platform admin multi-tenant organization oversight APIs (Task 028)."""

from __future__ import annotations

from datetime import datetime, timezone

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
            "SECRET_KEY": "admin-org-oversight-test-secret-key-at-least-64-characters-long",
            "OTP_PEPPER": "admin-org-oversight-otp-pepper-for-testing-purposes-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])
    monkeypatch.setattr(admin_routes, "audit_collection", db["audit_log"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _insert_user(db, *, email: str, role: str, admin_role: str | None = None) -> str:
    uid = ObjectId()
    doc = {
        "_id": uid,
        "first_name": role.title(),
        "last_name": "Tester",
        "email": email,
        "role": role,
        "status": "Active",
        "email_verified": True,
    }
    if admin_role:
        doc["admin_role"] = admin_role
    db["users"].insert_one(doc)
    return str(uid)


def _auth_header(cfg: EnterpriseSettings, uid: str, email: str, role: str) -> dict[str, str]:
    tok = AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email=email,
        role=role,
        expires_minutes=15,
        now=datetime.now(timezone.utc),
    )
    return {"Authorization": f"Bearer {tok}"}


def test_platform_admin_org_oversight_support_reason_and_permissions(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    owner_id = _insert_user(db, email="tenant-owner@iws.lk", role="BUSINESS")
    ver_admin = _insert_user(db, email="ver@iws.lk", role="ADMIN", admin_role="VERIFICATION_ADMIN")
    sup_admin = _insert_user(db, email="sup@iws.lk", role="ADMIN", admin_role="SUPPORT_ADMIN")
    ops_admin = _insert_user(db, email="ops@iws.lk", role="ADMIN", admin_role="ADMIN")

    h_owner = _auth_header(cfg, owner_id, "tenant-owner@iws.lk", "BUSINESS")
    h_ver = _auth_header(cfg, ver_admin, "ver@iws.lk", "ADMIN")
    h_sup = _auth_header(cfg, sup_admin, "sup@iws.lk", "ADMIN")
    h_ops = _auth_header(cfg, ops_admin, "ops@iws.lk", "ADMIN")

    org1 = client.post("/organizations", headers=h_owner, json={"display_name": "Matara Solar Ltd"}).json()[
        "organization"
    ]["organization_id"]
    org2 = client.post("/organizations", headers=h_owner, json={"display_name": "Negombo Port Services"}).json()[
        "organization"
    ]["organization_id"]

    # Unauthenticated and unauthorized roles fail closed
    assert client.get("/admin/organizations").status_code == 401
    assert client.get("/api/v1/admin/organizations", headers=h_owner).status_code == 403
    assert client.get("/admin/organizations", headers=h_ver).status_code == 403
    assert (
        client.get(
            f"/admin/organizations/{org1}",
            headers={**h_ver, "X-Support-Reason": "Unauthorized admin role inspection"},
        ).status_code
        == 403
    )

    # 1. SUPPORT_ADMIN and ADMIN list organizations with accurate lifecycle metrics
    list_sup = client.get("/admin/organizations", headers=h_sup)
    list_v1 = client.get("/api/v1/admin/organizations?search=matara", headers=h_ops)
    assert list_sup.status_code == 200 and list_v1.status_code == 200
    assert list_sup.json()["lifecycle_metrics"]["total"] == 2
    assert list_sup.json()["lifecycle_metrics"]["active"] == 2
    assert len(list_v1.json()["items"]) == 1
    assert list_v1.json()["items"][0]["organization"]["organization_id"] == org1

    # 2. Mandatory non-empty X-Support-Reason for org inspection + SUPPORT_ACCESS_GRANTED audit emission
    assert client.get(f"/admin/organizations/{org1}", headers=h_sup).status_code == 422
    assert (
        client.get(
            f"/admin/organizations/{org1}",
            headers={**h_sup, "X-Support-Reason": "short"},
        ).status_code
        == 422
    )
    assert db["organization_audit_logs"].count_documents({"event_type": "support_access_granted"}) == 0

    inspect_res = client.get(
        f"/api/v1/admin/organizations/{org1}",
        headers={**h_sup, "X-Support-Reason": "Ticket #9041 investigate tenant onboarding state"},
    )
    assert inspect_res.status_code == 200
    assert inspect_res.json()["organization"]["organization_id"] == org1
    assert inspect_res.json()["member_count"] == 1
    assert inspect_res.json()["support_reason"].startswith("Ticket #9041")
    audit_row = db["organization_audit_logs"].find_one({"event_type": "support_access_granted"})
    assert audit_row is not None and audit_row["organization_id"] == org1
    assert audit_row["scope_source"] == "platform_admin_oversight"

    # 3. SUPPORT_ADMIN cannot suspend/reactivate; ADMIN can suspend/reactivate
    assert (
        client.post(
            f"/admin/organizations/{org1}/suspend",
            headers=h_sup,
            json={"reason": "Support cannot suspend org"},
        ).status_code
        == 403
    )

    susp_res = client.post(
        f"/admin/organizations/{org1}/suspend",
        headers=h_ops,
        json={"reason": "Compliance review hold pending KYB"},
    )
    assert susp_res.status_code == 200
    assert susp_res.json()["status"] == "suspended"

    # Archived org remains inspectable for platform forensics under valid support reason
    assert client.post(f"/organizations/{org2}/archive", headers=h_owner).status_code == 200
    arch_inspect = client.get(
        f"/admin/organizations/{org2}",
        headers={**h_ops, "X-Support-Reason": "Compliance archival verification review"},
    )
    assert arch_inspect.status_code == 200
    assert arch_inspect.json()["organization"]["status"] == "archived"

    metrics_after = client.get("/admin/organizations", headers=h_ops).json()["lifecycle_metrics"]
    assert metrics_after["suspended"] == 1
    assert metrics_after["archived"] == 1
    assert metrics_after["active"] == 0

    react_res = client.post(f"/api/v1/admin/organizations/{org1}/reactivate", headers=h_ops)
    assert react_res.status_code == 200
    assert react_res.json()["status"] == "active"
