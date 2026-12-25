"""Integration tests for /uploads/*, /ai/* & /recommendations/* authorization (Task 023)."""

from __future__ import annotations

import os

import main as main_module
import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import ai_routes, recommendation_routes
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _seed_actors(db, cfg):
    svc = AccessTokenService(cfg.auth)
    actors = {}
    specs = (
        ("biz", "BUSINESS", None, "Active"),
        ("other_client", "CLIENT", None, "Active"),
        ("worker", "WORKER", None, "Active"),
        ("other_worker", "WORKER", None, "Active"),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN", "Active"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN", "Active"),
        ("super_admin", "ADMIN", "SUPER_ADMIN", "Active"),
        ("suspended", "WORKER", None, "Suspended"),
    )
    for label, role, admin_role, status in specs:
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": label,
            "last_name": "Tester",
            "email": f"{label}@iws.lk",
            "phone": "0771112222",
            "role": role,
            "status": status,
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


def test_private_upload_policy_suspended_and_verification_file_scoping(monkeypatch) -> None:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task023-upload-test-secret-key-at-least-64-characters-long-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(main_module, "db", db)
    monkeypatch.setattr(main_module, "tasks_collection", db["tasks"])

    actors = _seed_actors(db, cfg)

    os.makedirs(main_module.PRIVATE_UPLOAD_DIR, exist_ok=True)
    task_pdf = os.path.join(main_module.PRIVATE_UPLOAD_DIR, "_t023_contract.pdf")
    ver_pdf = os.path.join(main_module.PRIVATE_UPLOAD_DIR, "_t023_nic_verify.pdf")
    with open(task_pdf, "wb") as f1:
        f1.write(b"%PDF-1.4 task contract")
    with open(ver_pdf, "wb") as f2:
        f2.write(b"%PDF-1.4 verification doc")

    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Contract",
            "status": "ASSIGNED",
        }
    )
    db["files"].insert_one(
        {
            "file_id": "t023_task_file",
            "owner_id": actors["biz"]["id"],
            "task_id": str(task_id),
            "storage_name": "_t023_contract.pdf",
            "original_name": "contract.pdf",
        }
    )
    db["files"].insert_one(
        {
            "file_id": "t023_ver_file",
            "owner_id": actors["worker"]["id"],
            "file_category": "verification",
            "storage_name": "_t023_nic_verify.pdf",
            "original_name": "nic.pdf",
        }
    )

    try:
        client = TestClient(main_module.app)
        # Task file allowed for biz owner, assigned worker, super_admin; denied for outsiders, ver_admin & suspended
        assert client.get("/uploads/private/t023_task_file", headers=actors["biz"]["headers"]).status_code == 200
        assert client.get("/uploads/private/t023_task_file", headers=actors["worker"]["headers"]).status_code == 200
        assert client.get("/uploads/private/t023_task_file", headers=actors["super_admin"]["headers"]).status_code == 200
        assert client.get("/uploads/private/t023_task_file", headers=actors["other_client"]["headers"]).status_code == 403
        assert client.get("/uploads/private/t023_task_file", headers=actors["ver_admin"]["headers"]).status_code == 403
        assert (
            client.get("/uploads/profile-photos/any_photo.webp", headers=actors["suspended"]["headers"]).status_code
            in (401, 403)
        )

        # Verification file allowed for owner & VERIFICATION_ADMIN, denied for unrelated worker & SUPPORT_ADMIN
        assert client.get("/uploads/private/t023_ver_file", headers=actors["worker"]["headers"]).status_code == 200
        assert client.get("/uploads/private/t023_ver_file", headers=actors["ver_admin"]["headers"]).status_code == 200
        assert client.get("/uploads/private/t023_ver_file", headers=actors["other_worker"]["headers"]).status_code == 403
        assert client.get("/uploads/private/t023_ver_file", headers=actors["support_admin"]["headers"]).status_code == 403
    finally:
        for path in (task_pdf, ver_pdf):
            if os.path.exists(path):
                os.remove(path)


def test_ai_trust_score_idor_and_recommendations_business_parity(monkeypatch) -> None:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task023-ai-rec-secret-key-at-least-64-characters-long-here-yes",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(ai_routes, "users_collection", db["users"])
    monkeypatch.setattr(recommendation_routes, "tc", db["tasks"])
    monkeypatch.setattr(recommendation_routes, "applications_collection", db["applications"])
    monkeypatch.setattr("app.database.users_collection", db["users"])

    actors = _seed_actors(db, cfg)
    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)

    # AI Trust Score IDOR closed: unauthenticated -> 401, cross-user -> 403, self & admin -> 200
    worker_id = actors["worker"]["id"]
    assert client.get(f"/ai/trust-score/{worker_id}").status_code == 401
    for intruder in ("other_client", "other_worker", "biz"):
        assert client.get(f"/ai/trust-score/{worker_id}", headers=actors[intruder]["headers"]).status_code == 403
        assert (
            client.get(f"/api/v1/ai/trust-score/{worker_id}", headers=actors[intruder]["headers"]).status_code
            == 403
        )
    for allowed in ("worker", "ver_admin", "support_admin", "super_admin"):
        assert client.get(f"/ai/trust-score/{worker_id}", headers=actors[allowed]["headers"]).status_code == 200

    # Recommendations BUSINESS & SUPER_ADMIN parity
    assert client.get("/recommendations/top-workers", headers=actors["biz"]["headers"]).status_code == 200
    assert client.get("/api/v1/recommendations/top-workers", headers=actors["super_admin"]["headers"]).status_code == 200
    assert client.get("/recommendations/top-workers", headers=actors["worker"]["headers"]).status_code == 403
    assert client.get("/recommendations/top-workers", headers=actors["ver_admin"]["headers"]).status_code == 403

    assert client.get("/recommendations/jobs", headers=actors["worker"]["headers"]).status_code == 200
    assert client.get("/recommendations/jobs", headers=actors["biz"]["headers"]).status_code == 403
    assert client.get("/recommendations/jobs", headers=actors["ver_admin"]["headers"]).status_code == 403

    # AI skill & worker recommendations policy enforcement
    assert client.get("/ai/skill-recommendations", headers=actors["worker"]["headers"]).status_code == 200
    assert (
        client.post(
            "/ai/worker-recommendations",
            headers=actors["biz"]["headers"],
            json={"category": "Plumbing"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/ai/worker-recommendations",
            headers=actors["ver_admin"]["headers"],
            json={"category": "Plumbing"},
        ).status_code
        == 403
    )
