"""Integration tests for organization CRUD, workspace switching, settings, and export API routes (Task 023)."""

from __future__ import annotations

from datetime import datetime, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.routes import auth_routes
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "org-crud-routes-test-secret-key-at-least-64-characters-long-here",
            "OTP_PEPPER": "org-crud-routes-otp-pepper-for-testing-purposes-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )

    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _insert_user(db, *, email: str, role: str = "BUSINESS", status: str = "Active") -> str:
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Org",
            "last_name": "Tester",
            "email": email,
            "role": role,
            "status": status,
            "email_verified": True,
        }
    )
    return str(uid)


def _auth_header(cfg: EnterpriseSettings, uid: str, email: str, role: str = "BUSINESS") -> dict[str, str]:
    token = AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email=email,
        role=role,
        expires_minutes=15,
        now=datetime.now(timezone.utc),
    )
    return {"Authorization": f"Bearer {token}"}


def test_organization_crud_list_switch_settings_and_export_v1_parity(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    owner_id = _insert_user(db, email="owner@iws.lk")
    outsider_id = _insert_user(db, email="outsider@iws.lk", role="CLIENT")
    member_id = _insert_user(db, email="viewer@iws.lk", role="CLIENT")

    owner_headers = _auth_header(cfg, owner_id, "owner@iws.lk")
    outsider_headers = _auth_header(cfg, outsider_id, "outsider@iws.lk", role="CLIENT")
    viewer_headers = _auth_header(cfg, member_id, "viewer@iws.lk", role="CLIENT")

    # Unauthenticated calls fail closed with 401
    assert client.post("/organizations", json={"display_name": "Acme"}).status_code == 401
    assert client.get("/api/v1/organizations").status_code == 401

    # 1. Create organization via root endpoint
    create_res = client.post(
        "/organizations",
        headers=owner_headers,
        json={
            "display_name": "Kandy Facilities Co",
            "legal_name": "Kandy Facilities Co (Pvt) Ltd",
            "org_type": "enterprise",
            "contact_email": "ops@kandy.lk",
            "default_locale": "ta",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    org_id = created["organization"]["organization_id"]
    assert created["organization"]["slug"] == "kandy-facilities-co"
    assert created["membership"]["role"] == "owner"
    assert created["settings"]["default_locale"] == "ta"

    # 2. List organizations returns created workspace on both /organizations and /api/v1/organizations
    list_root = client.get("/organizations", headers=owner_headers)
    list_v1 = client.get("/api/v1/organizations", headers=owner_headers)
    assert list_root.status_code == 200 and list_v1.status_code == 200
    assert list_root.json()["meta"]["total"] == 1
    assert list_root.json()["items"][0]["organization"]["organization_id"] == org_id
    assert list_v1.json()["items"][0]["organization"]["slug"] == "kandy-facilities-co"

    # 3. Switch workspace (organization mode + personal mode + cross-tenant denial)
    switch_org = client.post(
        "/api/v1/organizations/switch",
        headers=owner_headers,
        json={"organization_id": org_id},
    )
    assert switch_org.status_code == 200
    assert switch_org.json()["mode"] == "organization"
    assert switch_org.json()["verified_by_server"] is True
    assert "organization:update" in switch_org.json()["effective_permissions"]

    switch_personal = client.post(
        "/organizations/switch",
        headers=owner_headers,
        json={"organization_id": None},
    )
    assert switch_personal.status_code == 200
    assert switch_personal.json()["mode"] == "personal"
    assert switch_personal.json()["organization_id"] is None

    assert (
        client.post(
            "/organizations/switch",
            headers=outsider_headers,
            json={"organization_id": org_id},
        ).status_code
        == 403
    )

    # 4. Get workspace & spoofed X-Organization-Id header rejection
    assert client.get(f"/api/v1/organizations/{org_id}", headers=owner_headers).status_code == 200
    assert client.get(f"/organizations/{org_id}", headers=outsider_headers).status_code == 403
    spoofed = {**owner_headers, "X-Organization-Id": "org_other_spoofed"}
    spoof_res = client.get(f"/organizations/{org_id}", headers=spoofed)
    assert spoof_res.status_code == 403

    # 5. Update profile (owner succeeds, viewer cannot update)
    now = datetime.now(timezone.utc)
    MongoMembershipRepository(db).add_member(
        OrganizationMemberEntity(
            member_id="mem_viewer_1",
            organization_id=org_id,
            user_id=member_id,
            role=MemberRole.VIEWER,
            status=MemberStatus.ACTIVE,
            joined_at=now,
            updated_at=now,
            join_method=JoinMethod.INVITATION,
        )
    )
    patch_denied = client.patch(
        f"/organizations/{org_id}",
        headers=viewer_headers,
        json={"display_name": "Viewer Hacked Name"},
    )
    assert patch_denied.status_code == 403

    patch_ok = client.patch(
        f"/api/v1/organizations/{org_id}",
        headers=owner_headers,
        json={"display_name": "Kandy Facilities Holdings", "country_code": "LK"},
    )
    assert patch_ok.status_code == 200
    assert patch_ok.json()["display_name"] == "Kandy Facilities Holdings"

    # 6. Settings read/update & non-billing export summary policy
    settings_get = client.get(f"/organizations/{org_id}/settings", headers=viewer_headers)
    assert settings_get.status_code == 200
    assert settings_get.json()["default_locale"] == "ta"

    export_ok = client.post(f"/api/v1/organizations/{org_id}/export-summary", headers=owner_headers)
    assert export_ok.status_code == 200
    assert export_ok.json()["billing_side_effects"] is False
    assert export_ok.json()["member_count"] == 2

    settings_put = client.put(
        f"/organizations/{org_id}/settings",
        headers=owner_headers,
        json={"data_export_enabled": False, "default_task_visibility": "organization_only"},
    )
    assert settings_put.status_code == 200
    assert settings_put.json()["data_export_enabled"] is False
    assert settings_put.json()["default_task_visibility"] == "organization_only"

    export_disabled = client.post(f"/organizations/{org_id}/export-summary", headers=owner_headers)
    assert export_disabled.status_code == 400
