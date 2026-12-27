"""Integration tests for organization membership listing, role updates, removal, leave, and ownership transfer (Task 025)."""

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
            "SECRET_KEY": "org-member-routes-test-secret-key-at-least-64-characters-long-here",
            "OTP_PEPPER": "org-member-routes-otp-pepper-for-testing-purposes",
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
            "last_name": "Member",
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


def test_membership_list_role_change_removal_leave_and_owner_transfer(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    owner_id = _insert_user(db, email="owner@jaffna.lk")
    admin_id = _insert_user(db, email="admin@jaffna.lk", role="CLIENT")
    member_id = _insert_user(db, email="member@jaffna.lk", role="CLIENT")
    viewer_id = _insert_user(db, email="viewer@jaffna.lk", role="CLIENT")
    outsider_id = _insert_user(db, email="outsider@jaffna.lk", role="CLIENT")

    owner_headers = _auth_header(cfg, owner_id, "owner@jaffna.lk")
    admin_headers = _auth_header(cfg, admin_id, "admin@jaffna.lk", role="CLIENT")
    member_headers = _auth_header(cfg, member_id, "member@jaffna.lk", role="CLIENT")
    viewer_headers = _auth_header(cfg, viewer_id, "viewer@jaffna.lk", role="CLIENT")
    outsider_headers = _auth_header(cfg, outsider_id, "outsider@jaffna.lk", role="CLIENT")

    create_res = client.post("/organizations", headers=owner_headers, json={"display_name": "Jaffna Logistics"})
    assert create_res.status_code == 201
    org_id = create_res.json()["organization"]["organization_id"]
    owner_member_id = create_res.json()["membership"]["member_id"]

    t0 = datetime.now(timezone.utc)
    mem_repo = MongoMembershipRepository(db)
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_admin",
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
            member_id="mem_worker",
            organization_id=org_id,
            user_id=member_id,
            role=MemberRole.MEMBER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_viewer",
            organization_id=org_id,
            user_id=viewer_id,
            role=MemberRole.VIEWER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )

    # 1. List members with filtering & /api/v1 parity; outsider denied 403
    list_root = client.get(f"/organizations/{org_id}/members?page=1&page_size=2", headers=viewer_headers)
    list_v1 = client.get(f"/api/v1/organizations/{org_id}/members?role=admin", headers=admin_headers)
    assert list_root.status_code == 200 and list_v1.status_code == 200
    assert list_root.json()["meta"]["total"] == 4
    assert len(list_root.json()["items"]) == 2
    assert [m["member_id"] for m in list_v1.json()["items"]] == ["mem_admin"]
    assert client.get(f"/organizations/{org_id}/members", headers=outsider_headers).status_code == 403

    # 2. Role updates: hierarchy & last-owner safety
    assert (
        client.patch(
            f"/organizations/{org_id}/members/mem_worker/role",
            headers=member_headers,
            json={"role": "admin"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/organizations/{org_id}/members/mem_worker/role",
            headers=admin_headers,
            json={"role": "owner"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/organizations/{org_id}/members/{owner_member_id}/role",
            headers=owner_headers,
            json={"role": "admin"},
        ).status_code
        == 400
    )

    promoted = client.patch(
        f"/api/v1/organizations/{org_id}/members/mem_worker/role",
        headers=admin_headers,
        json={"role": "admin"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"

    # 3. Sole owner cannot leave; viewer leaves voluntarily; self-delete rejected
    assert client.post(f"/organizations/{org_id}/leave", headers=owner_headers).status_code == 400
    left_viewer = client.post(f"/api/v1/organizations/{org_id}/leave", headers=viewer_headers)
    assert left_viewer.status_code == 200
    assert left_viewer.json()["status"] == "removed"
    assert client.get(f"/organizations/{org_id}/members", headers=viewer_headers).status_code == 403

    assert client.delete(f"/organizations/{org_id}/members/mem_admin", headers=admin_headers).status_code == 400
    removed_worker = client.delete(f"/organizations/{org_id}/members/mem_worker", headers=admin_headers)
    assert removed_worker.status_code == 200
    assert removed_worker.json()["status"] == "removed"

    # 4. Atomic ownership transfer & former owner can then leave
    assert (
        client.post(
            f"/organizations/{org_id}/transfer-ownership",
            headers=admin_headers,
            json={"target_member_id": "mem_admin"},
        ).status_code
        == 403
    )
    transferred = client.post(
        f"/api/v1/organizations/{org_id}/transfer-ownership",
        headers=owner_headers,
        json={"target_member_id": "mem_admin"},
    )
    assert transferred.status_code == 200
    tx_body = transferred.json()
    assert tx_body["organization"]["owner_user_id"] == admin_id
    assert tx_body["previous_owner"]["role"] == "admin"
    assert tx_body["new_owner"]["role"] == "owner"

    # New owner holds owner rights; previous owner (now admin) can safely leave
    prev_leave = client.post(f"/organizations/{org_id}/leave", headers=owner_headers)
    assert prev_leave.status_code == 200
    assert prev_leave.json()["status"] == "removed"
