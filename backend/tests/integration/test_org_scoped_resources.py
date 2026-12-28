"""Integration tests for tenant-scoped tasks, applications, dashboards, and private file uploads/downloads (Task 027)."""

from __future__ import annotations

import os
from datetime import datetime, timezone

import main as main_module
import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.routes import application_routes, auth_routes, client_routes, task_routes, user_routes
from app.utils import auth as auth_utils
from app.utils import helpers as helpers_mod
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "org-scoped-resources-test-secret-key-at-least-64-characters-here",
            "OTP_PEPPER": "org-scoped-resources-otp-pepper-for-testing-purposes-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(task_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(task_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(client_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(client_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(client_routes, "users_collection", db["users"])
    monkeypatch.setattr(application_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(application_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(user_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(user_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(user_routes, "users_collection", db["users"])
    monkeypatch.setattr(helpers_mod, "users_collection", db["users"])
    monkeypatch.setattr(helpers_mod, "notifications_collection", db["notifications"])
    monkeypatch.setattr(main_module, "db", db)
    monkeypatch.setattr(main_module, "tasks_collection", db["tasks"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _insert_user(db, *, email: str, role: str = "BUSINESS") -> str:
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": role.title(),
            "last_name": "Tester",
            "email": email,
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
    )
    return str(uid)


def _auth_header(cfg: EnterpriseSettings, uid: str, email: str, role: str = "BUSINESS") -> dict[str, str]:
    tok = AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email=email,
        role=role,
        expires_minutes=15,
        now=datetime.now(timezone.utc),
    )
    return {"Authorization": f"Bearer {tok}"}


def test_tenant_scoped_tasks_applications_dashboards_and_personal_compatibility(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    owner_a = _insert_user(db, email="owner-a@org.lk", role="BUSINESS")
    admin_a = _insert_user(db, email="admin-a@org.lk", role="CLIENT")
    viewer_a = _insert_user(db, email="viewer-a@org.lk", role="CLIENT")
    owner_b = _insert_user(db, email="owner-b@org.lk", role="BUSINESS")
    worker_ext = _insert_user(db, email="worker-ext@org.lk", role="WORKER")
    worker_member_a = _insert_user(db, email="worker-a@org.lk", role="WORKER")

    h_owner_a = _auth_header(cfg, owner_a, "owner-a@org.lk", role="BUSINESS")
    h_admin_a = _auth_header(cfg, admin_a, "admin-a@org.lk", role="CLIENT")
    h_viewer_a = _auth_header(cfg, viewer_a, "viewer-a@org.lk", role="CLIENT")
    h_owner_b = _auth_header(cfg, owner_b, "owner-b@org.lk", role="BUSINESS")
    h_worker_ext = _auth_header(cfg, worker_ext, "worker-ext@org.lk", role="WORKER")
    h_worker_a = _auth_header(cfg, worker_member_a, "worker-a@org.lk", role="WORKER")

    org_a = client.post("/organizations", headers=h_owner_a, json={"display_name": "Tenant Alpha"}).json()[
        "organization"
    ]["organization_id"]
    org_b = client.post("/organizations", headers=h_owner_b, json={"display_name": "Tenant Beta"}).json()[
        "organization"
    ]["organization_id"]

    t0 = datetime.now(timezone.utc)
    mem_repo = MongoMembershipRepository(db)
    for mid, uid, role in (
        ("mem_a_adm", admin_a, MemberRole.ADMIN),
        ("mem_a_view", viewer_a, MemberRole.VIEWER),
        ("mem_a_wrk", worker_member_a, MemberRole.MEMBER),
    ):
        mem_repo.add_member(
            OrganizationMemberEntity(
                member_id=mid,
                organization_id=org_a,
                user_id=uid,
                role=role,
                status=MemberStatus.ACTIVE,
                joined_at=t0,
                updated_at=t0,
                join_method=JoinMethod.INVITATION,
            )
        )

    # 1. Spoofed X-Organization-Id fails closed with 403
    assert (
        client.post(
            "/tasks/",
            headers={**h_owner_b, "X-Organization-Id": org_a},
            json={
                "title": "Spoofed Tenant Task",
                "category": "Plumbing",
                "budget": 2000,
                "description": "Attempted cross-tenant create",
            },
        ).status_code
        == 403
    )

    # 2. Viewer inside Org A cannot create org tasks; Personal mode cannot request organization_only visibility
    assert (
        client.post(
            "/tasks/",
            headers={**h_viewer_a, "X-Organization-Id": org_a},
            json={
                "title": "Viewer Blocked",
                "category": "Plumbing",
                "budget": 2000,
                "description": "Viewer cannot post",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/tasks/",
            headers=h_owner_a,
            json={
                "title": "Personal Forbidden Private",
                "category": "Plumbing",
                "budget": 2000,
                "description": "Invalid visibility for personal mode",
                "visibility": "organization_only",
            },
        ).status_code
        == 403
    )

    # 3. Create Personal task, Org A organization_only task, Org A marketplace_public task, and Org B task
    personal_res = client.post(
        "/tasks/",
        headers=h_owner_a,
        json={
            "title": "Personal Sink Fix",
            "category": "Plumbing",
            "budget": 1500,
            "description": "Personal home fix",
        },
    )
    assert personal_res.status_code == 200
    personal_task_id = personal_res.json()["id"]
    assert personal_res.json()["task"]["organizationId"] is None

    org_priv_res = client.post(
        "/api/v1/tasks/",
        headers={**h_owner_a, "X-Organization-Id": org_a},
        json={
            "title": "Org Alpha Internal Server Cabling",
            "category": "IT Support",
            "budget": 25000,
            "description": "Internal tenant work",
            "visibility": "organization_only",
        },
    )
    assert org_priv_res.status_code == 200
    org_priv_id = org_priv_res.json()["id"]
    assert org_priv_res.json()["task"]["organizationId"] == org_a
    assert org_priv_res.json()["task"]["visibility"] == "organization_only"

    org_pub_res = client.post(
        "/client/tasks",
        headers={**h_owner_a, "X-Organization-Id": org_a},
        json={
            "title": "Org Alpha Public Signage Install",
            "category": "Carpentry",
            "budget": 12000,
            "description": "Open marketplace task owned by Org Alpha",
            "visibility": "marketplace_public",
        },
    )
    assert org_pub_res.status_code == 200
    org_pub_id = org_pub_res.json()["id"]
    assert org_pub_res.json()["task"]["organizationId"] == org_a

    client.post(
        "/tasks/",
        headers={**h_owner_b, "X-Organization-Id": org_b},
        json={
            "title": "Org Beta Roof Repair",
            "category": "Roofing",
            "budget": 18000,
            "description": "Org Beta work",
        },
    )

    # 4. Listing & dashboard strict isolation
    personal_my = client.get("/tasks/my-tasks", headers=h_owner_a).json()["tasks"]
    assert [t["id"] for t in personal_my] == [personal_task_id]

    org_a_tasks = client.get("/client/tasks", headers={**h_admin_a, "X-Organization-Id": org_a}).json()
    assert {t["id"] for t in org_a_tasks} == {org_priv_id, org_pub_id}

    org_b_dash = client.get("/user/dashboard/client", headers={**h_owner_b, "X-Organization-Id": org_b}).json()
    assert org_b_dash["stats"]["tasksPosted"] == 1

    # Personal worker browse sees personal + marketplace_public, never organization_only; Org B sees only Org B
    ext_avail = client.get("/tasks/available", headers=h_worker_ext).json()["items"]
    ext_titles = {t["title"] for t in ext_avail}
    assert "Personal Sink Fix" in ext_titles
    assert "Org Alpha Public Signage Install" in ext_titles
    assert "Org Alpha Internal Server Cabling" not in ext_titles

    org_b_avail = client.get("/tasks/available", headers={**h_owner_b, "X-Organization-Id": org_b}).json()["items"]
    assert {t["title"] for t in org_b_avail} == {"Org Beta Roof Repair"}

    # 5. Cross-tenant & organization_only detail/mutation isolation
    assert client.get(f"/tasks/{org_priv_id}", headers=h_worker_ext).status_code == 403
    assert client.get(f"/tasks/{personal_task_id}", headers={**h_owner_a, "X-Organization-Id": org_a}).status_code == 403
    assert (
        client.put(
            f"/tasks/{org_priv_id}",
            headers={**h_owner_b, "X-Organization-Id": org_b},
            json={"title": "Cross Tenant Tamper"},
        ).status_code
        == 403
    )

    # 6. Organization settings allow_external_worker_applications controls Personal worker applications
    assert (
        client.post(
            "/applications/",
            headers=h_worker_ext,
            json={"task_id": org_priv_id, "proposal_message": "External sneaking into internal job"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/organizations/{org_a}/settings",
            headers=h_owner_a,
            json={"allow_external_worker_applications": False},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/applications/",
            headers=h_worker_ext,
            json={"task_id": org_pub_id, "proposal_message": "Should be blocked by org setting"},
        ).status_code
        == 403
    )
    # Internal Org Alpha worker can apply and Org Alpha admin can accept team tasks
    app_ok = client.post(
        "/applications/",
        headers={**h_worker_a, "X-Organization-Id": org_a},
        json={"task_id": org_priv_id, "proposal_message": "Ready from Org Alpha engineering team"},
    )
    assert app_ok.status_code == 200
    app_id = app_ok.json()["application"]["id"]
    assert app_ok.json()["application"]["organizationId"] == org_a

    # Accept by Org Alpha admin
    acc_res = client.put(
        f"/applications/{app_id}/accept",
        headers={**h_admin_a, "X-Organization-Id": org_a},
    )
    assert acc_res.status_code == 200


def test_tenant_scoped_private_file_upload_listing_and_download(monkeypatch) -> None:
    db, cfg, _unused_client = _build_env(monkeypatch)
    app_with_uploads = main_module.app
    app_with_uploads.dependency_overrides[get_db] = lambda: db
    client = TestClient(app_with_uploads)

    owner_a = _insert_user(db, email="files-owner-a@org.lk", role="BUSINESS")
    viewer_a = _insert_user(db, email="files-viewer-a@org.lk", role="CLIENT")
    member_a = _insert_user(db, email="files-member-a@org.lk", role="CLIENT")
    outsider_b = _insert_user(db, email="files-outsider@org.lk", role="BUSINESS")

    h_owner_a = _auth_header(cfg, owner_a, "files-owner-a@org.lk", role="BUSINESS")
    h_viewer_a = _auth_header(cfg, viewer_a, "files-viewer-a@org.lk", role="CLIENT")
    h_member_a = _auth_header(cfg, member_a, "files-member-a@org.lk", role="CLIENT")
    h_outsider_b = _auth_header(cfg, outsider_b, "files-outsider@org.lk", role="BUSINESS")

    org_a = client.post("/organizations", headers=h_owner_a, json={"display_name": "Colombo Storage"}).json()[
        "organization"
    ]["organization_id"]
    org_b = client.post("/organizations", headers=h_outsider_b, json={"display_name": "Galle Storage"}).json()[
        "organization"
    ]["organization_id"]

    t0 = datetime.now(timezone.utc)
    mem_repo = MongoMembershipRepository(db)
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_f_viewer",
            organization_id=org_a,
            user_id=viewer_a,
            role=MemberRole.VIEWER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem_f_member",
            organization_id=org_a,
            user_id=member_a,
            role=MemberRole.MEMBER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
            join_method=JoinMethod.INVITATION,
        )
    )

    uploaded_paths: list[str] = []
    try:
        # Unsafe executable upload blocked (415)
        bad_res = client.post(
            "/uploads/private",
            headers={**h_owner_a, "X-Organization-Id": org_a},
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad_res.status_code == 415

        # Org Viewer blocked from uploading or reading org private files
        viewer_up = client.post(
            "/uploads/private",
            headers={**h_viewer_a, "X-Organization-Id": org_a},
            files={"file": ("note.txt", b"viewer", "text/plain")},
        )
        assert viewer_up.status_code == 403

        # Org Owner uploads private contract PDF
        up_ok = client.post(
            "/uploads/private",
            headers={**h_owner_a, "X-Organization-Id": org_a},
            files={"file": ("tenant-sla.pdf", b"%PDF-1.4\nTenant SLA", "application/pdf")},
        )
        assert up_ok.status_code == 201
        file_id = up_ok.json()["file_id"]
        assert up_ok.json()["organization_id"] == org_a
        stored = db["files"].find_one({"file_id": file_id})
        assert stored is not None
        uploaded_paths.append(os.path.join(main_module.PRIVATE_UPLOAD_DIR, stored["storage_name"]))

        # Listing scoped strictly by workspace
        assert len(client.get("/uploads/private", headers={**h_member_a, "X-Organization-Id": org_a}).json()["items"]) == 1
        assert len(client.get("/uploads/private", headers={**h_outsider_b, "X-Organization-Id": org_b}).json()["items"]) == 0
        assert len(client.get("/uploads/private", headers=h_owner_a).json()["items"]) == 0

        # Authorized org member can download; viewer, outsider & cross-org header rejected (403)
        dl_ok = client.get(f"/uploads/private/{file_id}", headers={**h_member_a, "X-Organization-Id": org_a})
        assert dl_ok.status_code == 200
        assert b"Tenant SLA" in dl_ok.content

        assert client.get(f"/uploads/private/{file_id}", headers=h_viewer_a).status_code == 403
        assert client.get(f"/uploads/private/{file_id}", headers=h_outsider_b).status_code == 403
        assert (
            client.get(
                f"/uploads/private/{file_id}",
                headers={**h_outsider_b, "X-Organization-Id": org_b},
            ).status_code
            == 403
        )
    finally:
        app_with_uploads.dependency_overrides.clear()
        for p in uploaded_paths:
            if os.path.exists(p):
                os.remove(p)
