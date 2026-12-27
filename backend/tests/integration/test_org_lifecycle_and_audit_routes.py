"""Integration tests for organization lifecycle, entitlements, and redacted audit-log routes (Task 024)."""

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
            "SECRET_KEY": "org-lifecycle-routes-test-secret-key-at-least-64-characters-here",
            "OTP_PEPPER": "org-lifecycle-routes-otp-pepper-for-testing-purposes",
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


def _insert_user(db, *, email: str, role: str = "BUSINESS") -> str:
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Org",
            "last_name": "Tester",
            "email": email,
            "role": role,
            "status": "Active",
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


def test_org_lifecycle_transitions_workflow_blocker_entitlements_and_audit_logs(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    owner_id = _insert_user(db, email="owner@galle.lk")
    admin_id = _insert_user(db, email="admin@galle.lk", role="CLIENT")
    viewer_id = _insert_user(db, email="viewer@galle.lk", role="CLIENT")
    outsider_id = _insert_user(db, email="outsider@galle.lk", role="CLIENT")

    owner_headers = _auth_header(cfg, owner_id, "owner@galle.lk")
    admin_headers = _auth_header(cfg, admin_id, "admin@galle.lk", role="CLIENT")
    viewer_headers = _auth_header(cfg, viewer_id, "viewer@galle.lk", role="CLIENT")
    outsider_headers = _auth_header(cfg, outsider_id, "outsider@galle.lk", role="CLIENT")

    create_res = client.post(
        "/organizations",
        headers=owner_headers,
        json={"display_name": "Galle Engineering", "org_type": "enterprise"},
    )
    assert create_res.status_code == 201
    org_id = create_res.json()["organization"]["organization_id"]

    t0 = datetime.now(timezone.utc)
    mem_repo = MongoMembershipRepository(db)
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_admin_1",
            organization_id=org_id,
            user_id=admin_id,
            role=MemberRole.ADMIN,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_viewer_1",
            organization_id=org_id,
            user_id=viewer_id,
            role=MemberRole.VIEWER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )

    # 1. Non-billing entitlements & metering endpoint
    ent_res = client.get(f"/api/v1/organizations/{org_id}/entitlements", headers=viewer_headers)
    assert ent_res.status_code == 200
    ent_body = ent_res.json()
    assert ent_body["entitlement"]["plan_tier"] == "enterprise"
    assert ent_body["entitlement"]["billing_side_effects_enabled"] is False
    assert ent_body["usage"]["billing_triggered"] is False
    assert ent_body["seats"]["active_members"] == 3
    assert client.get(f"/organizations/{org_id}/entitlements", headers=outsider_headers).status_code == 403

    # 2. Suspend & reactivate authorization & read-only enforcement
    assert (
        client.post(
            f"/organizations/{org_id}/suspend",
            headers=admin_headers,
            json={"reason": "Admin must not suspend org"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/organizations/{org_id}/suspend",
            headers=owner_headers,
            json={"reason": "no"},
        ).status_code
        == 422
    )

    susp_res = client.post(
        f"/organizations/{org_id}/suspend",
        headers=owner_headers,
        json={"reason": "Scheduled maintenance hold"},
    )
    assert susp_res.status_code == 200
    assert susp_res.json()["status"] == "suspended"

    # Mutations blocked while suspended; read-only inspection & reactivation permitted
    assert (
        client.patch(
            f"/organizations/{org_id}",
            headers=owner_headers,
            json={"display_name": "Blocked Edit"},
        ).status_code
        == 403
    )
    assert client.get(f"/organizations/{org_id}/entitlements", headers=owner_headers).status_code == 200

    react_res = client.post(f"/api/v1/organizations/{org_id}/reactivate", headers=owner_headers)
    assert react_res.status_code == 200
    assert react_res.json()["status"] == "active"

    # 3. Active workflow guard blocks deletion-request and archive while open tasks exist
    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "organization_id": org_id,
            "client_id": owner_id,
            "title": "Active generator repair",
            "status": "OPEN",
        }
    )
    assert (
        client.post(
            f"/organizations/{org_id}/deletion-request",
            headers=owner_headers,
            json={"retention_days": 30},
        ).status_code
        == 400
    )
    assert client.post(f"/organizations/{org_id}/archive", headers=owner_headers).status_code == 400

    db["tasks"].update_one({"_id": task_id}, {"$set": {"status": "COMPLETED"}})

    del_res = client.post(
        f"/api/v1/organizations/{org_id}/deletion-request",
        headers=owner_headers,
        json={"retention_days": 45},
    )
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deletion_pending"
    assert del_res.json()["retention_until"] is not None

    # Owner can recover from deletion_pending via reactivate
    assert client.post(f"/organizations/{org_id}/reactivate", headers=owner_headers).status_code == 200

    # 4. Audit logs authorization, filtering & /api/v1 parity
    assert client.get(f"/organizations/{org_id}/audit-logs", headers=viewer_headers).status_code == 403
    audit_admin = client.get(f"/organizations/{org_id}/audit-logs?page=1&page_size=20", headers=admin_headers)
    audit_v1 = client.get(
        f"/api/v1/organizations/{org_id}/audit-logs?event_type=deletion_requested",
        headers=owner_headers,
    )
    assert audit_admin.status_code == 200 and audit_v1.status_code == 200
    assert audit_admin.json()["meta"]["total"] >= 4
    assert [ev["event_type"] for ev in audit_v1.json()["items"]] == ["deletion_requested"]

    # 5. Archiving closes the tenant workspace fail-closed against reactivation, switch, and member reads
    arch_res = client.post(f"/api/v1/organizations/{org_id}/archive", headers=owner_headers)
    assert arch_res.status_code == 200
    assert arch_res.json()["status"] == "archived"

    assert client.post(f"/organizations/{org_id}/reactivate", headers=owner_headers).status_code == 403
    assert client.get(f"/organizations/{org_id}/audit-logs", headers=owner_headers).status_code == 403
    assert (
        client.post(
            "/organizations/switch",
            headers=owner_headers,
            json={"organization_id": org_id},
        ).status_code
        == 403
    )
