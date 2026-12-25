"""Comprehensive Role x Action x Resource, IDOR, /api/v1 parity & race tests (Task 028)."""

from __future__ import annotations

import os
import threading
import uuid
from datetime import datetime, timezone

import main as main_module
import mongomock
import pytest
from app import database as db_module
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes
from app.infrastructure.database.repositories import MongoRoleGrantRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.authorization import (
    GrantEffect,
    GrantScope,
    Permission,
    RoleGrantEntity,
    RoleId,
    ScopeType,
)
from app.routes import (
    admin_routes,
    ai_routes,
    application_routes,
    chat_routes,
    client_routes,
    notification_routes,
    recommendation_routes,
    review_routes,
    task_routes,
    user_routes,
    worker_routes,
)
from app.shared.errors import DuplicateResourceError
from app.utils import auth as auth_utils
from app.utils import helpers as helper_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _bootstrap_matrix_env(monkeypatch):
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task028-matrix-regression-secret-key-at-least-64-characters-ok",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    mgr = MongoDatabaseManager(
        cfg.database,
        client_factory=lambda *args, **kwargs: mongomock.MongoClient(),
    )
    db = mgr.get_database()
    ensure_indexes(db)

    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(helper_utils, "users_collection", db["users"])
    monkeypatch.setattr(helper_utils, "notifications_collection", db["notifications"])
    for attr, col in (
        ("users_collection", "users"),
        ("applications_collection", "applications"),
        ("notifications_collection", "notifications"),
        ("messages_collection", "messages"),
        ("audit_collection", "audit_log"),
        ("invoices_collection", "invoices"),
        ("reviews_collection", "reviews"),
        ("tasks_collection", "tasks"),
    ):
        if hasattr(db_module, attr):
            monkeypatch.setattr(db_module, attr, db[col])

    for mod in (
        admin_routes,
        ai_routes,
        application_routes,
        chat_routes,
        client_routes,
        notification_routes,
        recommendation_routes,
        review_routes,
        task_routes,
        user_routes,
        worker_routes,
    ):
        for attr, col in (
            ("users_collection", "users"),
            ("tasks_collection", "tasks"),
            ("tc", "tasks"),
            ("applications_collection", "applications"),
            ("notifications_collection", "notifications"),
            ("messages_collection", "messages"),
            ("reviews_collection", "reviews"),
            ("audit_collection", "audit_log"),
        ):
            if hasattr(mod, attr):
                monkeypatch.setattr(mod, attr, db[col])

    app = create_app(custom_settings=cfg, custom_db_manager=mgr, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _seed_matrix_actors(db, cfg):
    svc = AccessTokenService(cfg.auth)
    specs = (
        ("client", "CLIENT", None, "Active"),
        ("other_client", "CLIENT", None, "Active"),
        ("biz", "BUSINESS", None, "Active"),
        ("worker", "WORKER", None, "Active"),
        ("other_worker", "WORKER", None, "Active"),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN", "Active"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN", "Active"),
        ("ops_admin", "ADMIN", "ADMIN", "Active"),
        ("super_admin", "ADMIN", "SUPER_ADMIN", "Active"),
        ("suspended_biz", "BUSINESS", None, "Suspended"),
    )
    actors = {}
    for label, role, admin_role, status in specs:
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": label,
            "last_name": "Matrix",
            "email": f"{label}@iws.lk",
            "phone": "0775551234",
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


def test_complete_role_by_action_and_api_v1_parity_matrix(monkeypatch) -> None:
    db, cfg, client = _bootstrap_matrix_env(monkeypatch)
    actors = _seed_matrix_actors(db, cfg)

    sample_task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": sample_task_id,
            "client_id": actors["biz"]["id"],
            "title": "Sample task",
            "status": "OPEN",
        }
    )

    matrix = [
        # (method, path, payload, allowed_labels, denied_labels)
        (
            "GET",
            "/client/dashboard",
            None,
            ("client", "biz", "ops_admin", "super_admin"),
            ("worker", "ver_admin", "support_admin", "suspended_biz"),
        ),
        (
            "GET",
            "/worker/dashboard",
            None,
            ("worker", "ops_admin", "super_admin"),
            ("client", "biz", "ver_admin", "support_admin", "suspended_biz"),
        ),
        (
            "GET",
            "/recommendations/jobs",
            None,
            ("worker", "ops_admin", "super_admin"),
            ("client", "biz", "ver_admin", "support_admin"),
        ),
        (
            "GET",
            "/recommendations/top-workers",
            None,
            ("client", "biz", "ops_admin", "super_admin"),
            ("worker", "ver_admin", "support_admin"),
        ),
        (
            "GET",
            "/admin/top-workers",
            None,
            ("ver_admin", "ops_admin", "super_admin"),
            ("client", "biz", "worker", "support_admin"),
        ),
        (
            "GET",
            "/admin/applications",
            None,
            ("support_admin", "ops_admin", "super_admin"),
            ("client", "biz", "worker", "ver_admin"),
        ),
        (
            "GET",
            "/admin/security-events",
            None,
            ("ops_admin", "super_admin"),
            ("client", "biz", "worker", "ver_admin", "support_admin"),
        ),
        (
            "GET",
            "/admin/admins",
            None,
            ("ops_admin", "super_admin"),
            ("client", "biz", "worker", "ver_admin", "support_admin"),
        ),
        (
            "GET",
            "/health/diagnostics",
            None,
            ("ops_admin", "super_admin"),
            ("client", "biz", "worker", "ver_admin", "support_admin"),
        ),
        (
            "GET",
            "/admin/authz/catalog",
            None,
            ("ops_admin", "super_admin"),
            ("client", "biz", "worker", "ver_admin", "support_admin"),
        ),
        (
            "POST",
            "/admin/invite",
            {"email": "invitee-matrix@iws.lk", "admin_role": "SUPPORT_ADMIN"},
            ("super_admin",),
            ("client", "biz", "worker", "ver_admin", "support_admin", "ops_admin"),
        ),
    ]

    for method, path, body, allowed_labels, denied_labels in matrix:
        assert client.request(method, path, json=body).status_code == 401
        for label in allowed_labels:
            r_legacy = client.request(method, path, headers=actors[label]["headers"], json=body)
            assert r_legacy.status_code == 200, f"Expected 200 for {label} on {method} {path}, got {r_legacy.status_code}"
            if not path.startswith("/health/"):
                r_v1 = client.request(method, f"/api/v1{path}", headers=actors[label]["headers"], json=body)
                if path != "/admin/invite":
                    assert r_v1.status_code == 200
        for label in denied_labels:
            r_denied = client.request(method, path, headers=actors[label]["headers"], json=body)
            assert r_denied.status_code in (401, 403), (
                f"Expected 401/403 for {label} on {method} {path}, got {r_denied.status_code}"
            )
            if label != "suspended_biz":
                assert r_denied.status_code == 403
            if not path.startswith("/health/"):
                r_v1_denied = client.request(method, f"/api/v1{path}", headers=actors[label]["headers"], json=body)
                assert r_v1_denied.status_code == r_denied.status_code


def test_cross_tenant_idor_matrix_across_all_resource_domains(monkeypatch) -> None:
    db, cfg, client = _bootstrap_matrix_env(monkeypatch)
    actors = _seed_matrix_actors(db, cfg)

    task_id = ObjectId()
    app_id = ObjectId()
    notif_id = ObjectId()

    db["tasks"].insert_one(
        {
            "_id": task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Completed Contract",
            "budget": 15000,
            "status": "COMPLETED",
        }
    )
    db["applications"].insert_one(
        {
            "_id": app_id,
            "task_id": str(task_id),
            "client_id": actors["biz"]["id"],
            "worker_id": actors["worker"]["id"],
            "status": "APPLIED",
        }
    )
    db["invoices"].insert_one(
        {
            "invoice_number": "INV-MAT-1",
            "task_id": str(task_id),
            "client_id": actors["biz"]["id"],
            "worker_id": actors["worker"]["id"],
            "amount_lkr": 15000,
            "status": "PAID_SANDBOX",
        }
    )
    db["notifications"].insert_one(
        {
            "_id": notif_id,
            "user_id": actors["biz"]["id"],
            "message": "Private alert",
            "read": False,
        }
    )

    idor_probes = [
        ("GET", f"/admin/authz/users/{actors['biz']['id']}", None, "other_client"),
        ("GET", f"/tasks/{task_id}/applications", None, "other_client"),
        ("PUT", f"/tasks/{task_id}", {"title": "Hijack"}, "other_client"),
        ("DELETE", f"/tasks/{task_id}", None, "other_client"),
        ("GET", f"/client/tasks/{task_id}/applications", None, "other_client"),
        ("PUT", f"/client/applications/{app_id}/reject", None, "other_client"),
        ("PUT", f"/applications/{app_id}/reject", None, "other_client"),
        ("POST", f"/worker/jobs/{task_id}/progress", {"message": "Hi"}, "other_worker"),
        ("POST", f"/worker/jobs/{task_id}/dispute", {"reason": "Hijack"}, "other_worker"),
        ("GET", f"/tasks/{task_id}/invoice", None, "other_client"),
        ("GET", f"/tasks/{task_id}/invoice", None, "other_worker"),
        ("GET", f"/tasks/{task_id}/invoice", None, "ver_admin"),
        (
            "POST",
            "/reviews/",
            {"task_id": str(task_id), "reviewee_id": actors["worker"]["id"], "rating": 5, "comment": "Fake"},
            "other_client",
        ),
        ("GET", f"/chat/{task_id}", None, "other_worker"),
        (
            "POST",
            "/chat/send",
            {"task_id": str(task_id), "receiver_id": actors["biz"]["id"], "text": "Sneak"},
            "other_worker",
        ),
        ("PUT", f"/notifications/{notif_id}/read", None, "other_client"),
        ("PUT", f"/notifications/{notif_id}/read", None, "super_admin"),
        ("GET", f"/ai/trust-score/{actors['worker']['id']}", None, "other_client"),
        ("GET", f"/ai/trust-score/{actors['worker']['id']}", None, "other_worker"),
    ]

    for method, path, body, attacker in idor_probes:
        res_legacy = client.request(method, path, headers=actors[attacker]["headers"], json=body)
        assert res_legacy.status_code == 403, f"IDOR probe escaped {attacker} {method} {path}: {res_legacy.status_code}"
        res_v1 = client.request(method, f"/api/v1{path}", headers=actors[attacker]["headers"], json=body)
        assert res_v1.status_code == 403

    # Verify /uploads/private IDOR isolation using main_module
    monkeypatch.setattr(main_module, "db", db)
    monkeypatch.setattr(main_module, "tasks_collection", db["tasks"])
    os.makedirs(main_module.PRIVATE_UPLOAD_DIR, exist_ok=True)
    private_path = os.path.join(main_module.PRIVATE_UPLOAD_DIR, "_t028_idor.pdf")
    with open(private_path, "wb") as f:
        f.write(b"%PDF-1.4 matrix")
    db["files"].insert_one(
        {
            "file_id": "t028_private_pdf",
            "owner_id": actors["biz"]["id"],
            "task_id": str(task_id),
            "storage_name": "_t028_idor.pdf",
            "original_name": "contract.pdf",
        }
    )
    try:
        main_client = TestClient(main_module.app)
        assert main_client.get("/uploads/private/t028_private_pdf", headers=actors["other_client"]["headers"]).status_code == 403
        assert main_client.get("/uploads/private/t028_private_pdf", headers=actors["biz"]["headers"]).status_code == 200
    finally:
        if os.path.exists(private_path):
            os.remove(private_path)


def test_grant_duplicate_race_and_unique_sparse_regrant_safety() -> None:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    repo = MongoRoleGrantRepository(db)

    now = datetime.now(timezone.utc)
    g1 = RoleGrantEntity(
        grant_id=str(uuid.uuid4()),
        user_id="target-race-1",
        effect=GrantEffect.ALLOW,
        role_id=None,
        permissions=frozenset({Permission.DISPUTE_READ}),
        scope=GrantScope(scope_type=ScopeType.PLATFORM, scope_id="*"),
        granted_by="super-1",
        reason="Initial shift",
        source="admin_grant",
        created_at=now,
    )
    repo.create_grant(g1)

    # Duplicate active grant with identical tuple is rejected atomically (sparse unique index)
    g2 = RoleGrantEntity(
        grant_id=str(uuid.uuid4()),
        user_id="target-race-1",
        effect=GrantEffect.ALLOW,
        role_id=None,
        permissions=frozenset({Permission.DISPUTE_READ}),
        scope=GrantScope(scope_type=ScopeType.PLATFORM, scope_id="*"),
        granted_by="super-1",
        reason="Concurrent duplicate attempt",
        source="admin_grant",
        created_at=now,
    )
    with pytest.raises(DuplicateResourceError):
        repo.create_grant(g2)

    # Concurrent grant thread contention yields at most 1 successful creation
    lock = threading.Lock()
    outcomes = []

    def _attempt(idx: int) -> None:
        entity = RoleGrantEntity(
            grant_id=str(uuid.uuid4()),
            user_id="target-race-thread",
            effect=GrantEffect.ALLOW,
            role_id=RoleId.SUPPORT_ADMIN,
            permissions=frozenset(),
            scope=GrantScope(scope_type=ScopeType.PLATFORM, scope_id="*"),
            granted_by="super-1",
            reason=f"Worker thread {idx}",
            source="admin_grant",
            created_at=now,
        )
        try:
            with lock:
                repo.create_grant(entity)
                outcomes.append("ok")
        except DuplicateResourceError:
            with lock:
                outcomes.append("dup")

    threads = [threading.Thread(target=_attempt, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert outcomes.count("ok") == 1
    assert outcomes.count("dup") == 5

    # After revoking the active grant, re-granting the exact same tuple succeeds cleanly
    active = repo.list_grants_for_user("target-race-1")
    assert len(active) == 1
    repo.revoke_grant(active[0].grant_id, revoked_by="super-1", revoked_at=now, reason="Ended")
    regrant = RoleGrantEntity(
        grant_id=str(uuid.uuid4()),
        user_id="target-race-1",
        effect=GrantEffect.ALLOW,
        role_id=None,
        permissions=frozenset({Permission.DISPUTE_READ}),
        scope=GrantScope(scope_type=ScopeType.PLATFORM, scope_id="*"),
        granted_by="super-1",
        reason="Re-granted shift",
        source="admin_grant",
        created_at=now,
    )
    saved = repo.create_grant(regrant)
    assert saved.grant_id == regrant.grant_id
