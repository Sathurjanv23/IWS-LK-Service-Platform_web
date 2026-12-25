"""Integration tests for task lifecycle authorization and GET /tasks/{id}/invoice IDOR fix (Task 021)."""

from __future__ import annotations

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import task_routes
from app.utils import auth as auth_utils
from app.utils import helpers as helper_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _setup_task_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task-authz-test-secret-key-at-least-64-characters-long-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(helper_utils, "users_collection", db["users"])
    monkeypatch.setattr(helper_utils, "notifications_collection", db["notifications"])
    monkeypatch.setattr(task_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(task_routes, "applications_collection", db["applications"])
    monkeypatch.setattr("app.database.invoices_collection", db["invoices"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _seed_actors(db, cfg):
    svc = AccessTokenService(cfg.auth)
    actors = {}
    specs = (
        ("biz", "BUSINESS", None),
        ("other_client", "CLIENT", None),
        ("other_biz", "BUSINESS", None),
        ("worker", "WORKER", None),
        ("other_worker", "WORKER", None),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN"),
        ("super_admin", "ADMIN", "SUPER_ADMIN"),
    )
    for label, role, admin_role in specs:
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": label,
            "last_name": "Tester",
            "email": f"{label}@iws.lk",
            "phone": "0771234567",
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
        if admin_role:
            doc["admin_role"] = admin_role
        db["users"].insert_one(doc)
        actors[label] = {
            "id": str(uid),
            "headers": {"Authorization": f"Bearer {svc.create_access_token(str(uid), doc['email'], role)}"},
        }
    return actors


def test_task_lifecycle_business_parity_and_ownership_guards(monkeypatch) -> None:
    db, cfg, client = _setup_task_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    # BUSINESS creates and lists tasks on both legacy and /api/v1 prefixes
    created = client.post(
        "/tasks/",
        headers=actors["biz"]["headers"],
        json={
            "title": "AC servicing for office",
            "category": "HVAC",
            "budget": 18500,
            "description": "Annual servicing of 4 split units",
            "address": "12 Galle Rd, Colombo 03",
            "contact_number": "0779998888",
        },
    )
    assert created.status_code == 200
    task_id = created.json()["task"]["id"]

    # Non-creators blocked from creating or listing client my-tasks
    for role_label in ("worker", "ver_admin", "support_admin"):
        assert (
            client.post(
                "/tasks/",
                headers=actors[role_label]["headers"],
                json={
                    "title": "Blocked create",
                    "category": "Plumbing",
                    "budget": 5000,
                    "description": "Should fail policy check",
                },
            ).status_code
            == 403
        )
        assert client.get("/tasks/my-tasks", headers=actors[role_label]["headers"]).status_code == 403

    assert client.get("/api/v1/tasks/my-tasks", headers=actors["biz"]["headers"]).status_code == 200
    assert client.get("/tasks/my-tasks", headers=actors["super_admin"]["headers"]).status_code == 200

    # Cross-client and non-owner mutations rejected
    for attacker in ("other_client", "other_biz", "worker", "ver_admin"):
        assert (
            client.put(
                f"/tasks/{task_id}",
                headers=actors[attacker]["headers"],
                json={"title": "Tampered"},
            ).status_code
            == 403
        )
        assert client.get(f"/tasks/{task_id}/applications", headers=actors[attacker]["headers"]).status_code == 403
        assert client.post(f"/tasks/{task_id}/otp/generate", headers=actors[attacker]["headers"]).status_code == 403
        assert client.delete(f"/tasks/{task_id}", headers=actors[attacker]["headers"]).status_code == 403

    # Detail masking: owner & super_admin see contactNumber, unrelated worker does not
    owner_detail = client.get(f"/tasks/{task_id}", headers=actors["biz"]["headers"]).json()
    other_detail = client.get(f"/tasks/{task_id}", headers=actors["other_worker"]["headers"]).json()
    assert owner_detail.get("contactNumber") == "0779998888"
    assert "contactNumber" not in other_detail

    # Assign worker and test worker-complete + confirm-completion + OTP ownership
    db["tasks"].update_one(
        {"_id": ObjectId(task_id)},
        {"$set": {"status": "ASSIGNED", "assigned_worker_id": actors["worker"]["id"]}},
    )
    assert (
        client.put(f"/tasks/{task_id}/worker-complete", headers=actors["other_worker"]["headers"]).status_code
        == 403
    )
    assert (
        client.post(
            f"/tasks/{task_id}/otp/verify",
            headers=actors["other_worker"]["headers"],
            json={"otp": "123456", "otp_type": "START"},
        ).status_code
        == 403
    )
    assert (
        client.put(f"/tasks/{task_id}/worker-complete", headers=actors["worker"]["headers"]).status_code
        == 200
    )
    assert (
        client.put(f"/tasks/{task_id}/confirm-completion", headers=actors["other_client"]["headers"]).status_code
        == 403
    )
    assert (
        client.put(f"/tasks/{task_id}/confirm-completion", headers=actors["biz"]["headers"]).status_code
        == 200
    )

    # SUPPORT_ADMIN can cancel an open task via policy exception
    open_task_id = ObjectId()
    db["tasks"].insert_one({"_id": open_task_id, "client_id": actors["biz"]["id"], "title": "Open", "status": "OPEN"})
    assert (
        client.put(f"/tasks/{open_task_id}/cancel", headers=actors["support_admin"]["headers"]).status_code
        == 200
    )


def test_task_invoice_idor_closed_for_non_participants(monkeypatch) -> None:
    db, cfg, client = _setup_task_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    # 1) Persisted invoice in invoices_collection
    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Completed Generator Repair",
            "budget": 45000,
            "status": "COMPLETED",
        }
    )
    db["invoices"].insert_one(
        {
            "invoice_number": "INV-TEST-001",
            "task_id": str(task_id),
            "client_id": actors["biz"]["id"],
            "worker_id": actors["worker"]["id"],
            "client_name": "Biz Tester",
            "worker_name": "Worker Tester",
            "amount_lkr": 45000,
            "status": "PAID_SANDBOX",
        }
    )

    # 2) Fallback on-the-fly invoice with no invoices_collection document
    fallback_task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": fallback_task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Fallback Invoice Job",
            "budget": 12000,
            "status": "COMPLETED",
        }
    )

    for tid in (str(task_id), str(fallback_task_id)):
        # Task owner, assigned worker, support admin, and super admin succeed
        for allowed_actor in ("biz", "worker", "support_admin", "super_admin"):
            res = client.get(f"/tasks/{tid}/invoice", headers=actors[allowed_actor]["headers"])
            assert res.status_code == 200

        # Non-participants and VERIFICATION_ADMIN are blocked on both routes
        for attacker in ("other_client", "other_biz", "other_worker", "ver_admin"):
            assert client.get(f"/tasks/{tid}/invoice", headers=actors[attacker]["headers"]).status_code == 403
            assert (
                client.get(f"/api/v1/tasks/{tid}/invoice", headers=actors[attacker]["headers"]).status_code
                == 403
            )

    denied_audits = list(
        db["authz_audit_logs"].find({"event_type": "access_denied", "permission": "invoice:read"})
    )
    assert len(denied_audits) >= 16
