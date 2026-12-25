"""Integration tests for client_routes, worker_routes, BUSINESS parity & dispute IDOR fix (Task 020)."""

from __future__ import annotations

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import client_routes, worker_routes
from app.utils import auth as auth_utils
from app.utils import helpers as helper_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "client-worker-authz-secret-key-at-least-64-characters-long",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(helper_utils, "users_collection", db["users"])
    monkeypatch.setattr(helper_utils, "notifications_collection", db["notifications"])
    for mod in (client_routes, worker_routes):
        for attr, col in (
            ("users_collection", "users"),
            ("tasks_collection", "tasks"),
            ("applications_collection", "applications"),
            ("notifications_collection", "notifications"),
        ):
            if hasattr(mod, attr):
                monkeypatch.setattr(mod, attr, db[col])
    if hasattr(worker_routes, "reviews_collection"):
        monkeypatch.setattr(worker_routes, "reviews_collection", db["reviews"])
    if hasattr(worker_routes, "invoices_collection"):
        monkeypatch.setattr(worker_routes, "invoices_collection", db["invoices"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def test_client_business_parity_and_application_idor_guards(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    svc = AccessTokenService(cfg.auth)

    actors = {}
    for label, role in (
        ("biz", "BUSINESS"),
        ("other_client", "CLIENT"),
        ("worker", "WORKER"),
    ):
        uid = ObjectId()
        db["users"].insert_one(
            {
                "_id": uid,
                "first_name": label,
                "last_name": "User",
                "email": f"{label}@iws.lk",
                "role": role,
                "status": "Active",
                "email_verified": True,
            }
        )
        actors[label] = {
            "id": str(uid),
            "headers": {"Authorization": f"Bearer {svc.create_access_token(str(uid), f'{label}@iws.lk', role)}"},
        }

    # BUSINESS can create task and view client dashboard/tasks
    created_task = client.post(
        "/client/tasks",
        headers=actors["biz"]["headers"],
        json={
            "title": "Office network cabling",
            "description": "Install 8 ethernet drops in office wing",
            "category": "Electrical",
            "budget": 25000,
        },
    )
    assert created_task.status_code == 200
    assert client.get("/client/dashboard", headers=actors["biz"]["headers"]).status_code == 200
    assert client.get("/client/tasks", headers=actors["biz"]["headers"]).status_code == 200

    # Other client cannot view or accept/reject applications on BUSINESS task
    other_task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": other_task_id,
            "client_id": actors["biz"]["id"],
            "title": "Protected task",
            "status": "OPEN",
        }
    )
    app_id = ObjectId()
    db["applications"].insert_one(
        {
            "_id": app_id,
            "task_id": str(other_task_id),
            "client_id": actors["biz"]["id"],
            "worker_id": actors["worker"]["id"],
            "status": "APPLIED",
        }
    )

    assert (
        client.get(
            f"/client/tasks/{other_task_id}/applications",
            headers=actors["other_client"]["headers"],
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/client/applications/{app_id}/reject",
            headers=actors["other_client"]["headers"],
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/client/tasks/{other_task_id}/applications",
            headers=actors["biz"]["headers"],
        ).status_code
        == 200
    )


def test_dispute_idor_closed_and_role_boundaries_enforced(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    svc = AccessTokenService(cfg.auth)

    users = {}
    for label, role, admin_role in (
        ("owner_biz", "BUSINESS", None),
        ("assigned_worker", "WORKER", None),
        ("unrelated_worker", "WORKER", None),
        ("unrelated_client", "CLIENT", None),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN"),
    ):
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": label,
            "last_name": "Account",
            "email": f"{label}@iws.lk",
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
        if admin_role:
            doc["admin_role"] = admin_role
        db["users"].insert_one(doc)
        users[label] = {
            "id": str(uid),
            "headers": {"Authorization": f"Bearer {svc.create_access_token(str(uid), doc['email'], role)}"},
        }

    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "title": "Plumbing repair",
            "client_id": users["owner_biz"]["id"],
            "assigned_worker_id": users["assigned_worker"]["id"],
            "status": "IN_PROGRESS",
        }
    )

    # Confirm CLIENT/BUSINESS access denied string compatibility on worker endpoints
    denied_profile = client.get("/worker/profile", headers=users["unrelated_client"]["headers"])
    assert denied_profile.status_code == 403
    assert "access denied" in denied_profile.json()["detail"].lower()

    # Unrelated worker, unrelated client, and VERIFICATION_ADMIN are all blocked from filing a dispute (403 IDOR fix!)
    for attacker in ("unrelated_worker", "unrelated_client", "ver_admin"):
        res = client.post(
            f"/worker/jobs/{task_id}/dispute",
            headers=users[attacker]["headers"],
            json={"reason": "Unauthorized status flip attempt"},
        )
        assert res.status_code == 403

    assert db["tasks"].find_one({"_id": task_id})["status"] == "IN_PROGRESS"

    # Unassigned worker cannot update progress or request completion
    assert (
        client.post(
            f"/worker/jobs/{task_id}/progress",
            headers=users["unrelated_worker"]["headers"],
            json={"status": "IN_PROGRESS"},
        ).status_code
        == 403
    )

    # Assigned worker or SUPPORT_ADMIN can legitimately file dispute
    ok = client.post(
        f"/worker/jobs/{task_id}/dispute",
        headers=users["assigned_worker"]["headers"],
        json={"reason": "Scope disagreement"},
    )
    assert ok.status_code == 200
    assert db["tasks"].find_one({"_id": task_id})["status"] == "DISPUTED"

    support_ok = client.post(
        f"/api/v1/worker/jobs/{task_id}/dispute",
        headers=users["support_admin"]["headers"],
        json={"reason": "Support arbitration note"},
    )
    assert support_ok.status_code == 200
