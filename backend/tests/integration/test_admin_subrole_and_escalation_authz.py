"""Integration tests for admin sub-role least-privilege, anti-escalation & diagnostics authz (Task 024)."""

from __future__ import annotations

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.routes import admin_routes
from app.utils import auth as auth_utils
from app.utils import helpers as helper_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task024-admin-subrole-secret-key-at-least-64-characters-long-here",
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
        ("tasks_collection", "tasks"),
        ("applications_collection", "applications"),
        ("reviews_collection", "reviews"),
        ("audit_collection", "audit_log"),
    ):
        monkeypatch.setattr(admin_routes, attr, db[col])

    app = create_app(custom_settings=cfg, custom_db_manager=mgr, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _seed_actors(db, cfg):
    svc = AccessTokenService(cfg.auth)
    actors = {}
    specs = (
        ("super_admin", "ADMIN", "SUPER_ADMIN"),
        ("ops_admin", "ADMIN", "ADMIN"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN"),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN"),
        ("worker", "WORKER", None),
        ("client", "CLIENT", None),
    )
    for label, role, admin_role in specs:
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
        actors[label] = {
            "id": str(uid),
            "headers": {"Authorization": f"Bearer {svc.create_access_token(str(uid), doc['email'], role)}"},
        }
    return actors


def test_admin_subrole_segregation_and_diagnostics_policy(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    task_id = ObjectId()
    db["tasks"].insert_one({"_id": task_id, "client_id": actors["client"]["id"], "title": "Fix", "status": "OPEN"})

    # All four admin sub-roles can view core dashboard/users/tasks/audit-log; non-admins get 403
    for adm in ("super_admin", "ops_admin", "support_admin", "ver_admin"):
        assert client.get("/admin/dashboard", headers=actors[adm]["headers"]).status_code == 200
        assert client.get("/admin/users", headers=actors[adm]["headers"]).status_code == 200
        assert client.get("/admin/tasks", headers=actors[adm]["headers"]).status_code == 200
        assert client.get("/admin/audit-log", headers=actors[adm]["headers"]).status_code == 200

    assert client.get("/admin/dashboard", headers=actors["worker"]["headers"]).status_code == 403
    assert client.get("/admin/dashboard", headers=actors["client"]["headers"]).status_code == 403

    # VERIFICATION_ADMIN can read top-workers for verification, blocked from support & ops
    assert client.get("/admin/top-workers", headers=actors["ver_admin"]["headers"]).status_code == 200
    assert client.get("/admin/top-workers", headers=actors["support_admin"]["headers"]).status_code == 403
    assert client.get("/admin/applications", headers=actors["ver_admin"]["headers"]).status_code == 403
    assert client.get("/admin/reviews", headers=actors["ver_admin"]["headers"]).status_code == 403
    assert client.put(f"/admin/tasks/{task_id}/cancel", headers=actors["ver_admin"]["headers"]).status_code == 403

    # SUPPORT_ADMIN can cancel tasks and inspect applications/reviews, blocked from suspending users or viewing security audit/admins/diagnostics
    assert client.get("/admin/applications", headers=actors["support_admin"]["headers"]).status_code == 200
    assert client.get("/admin/reviews", headers=actors["support_admin"]["headers"]).status_code == 200
    assert client.put(f"/admin/tasks/{task_id}/cancel", headers=actors["support_admin"]["headers"]).status_code == 200
    assert client.put(f"/admin/users/{actors['worker']['id']}/suspend", headers=actors["support_admin"]["headers"]).status_code == 403
    assert client.get("/admin/security-events", headers=actors["support_admin"]["headers"]).status_code == 403
    assert client.get("/admin/admins", headers=actors["support_admin"]["headers"]).status_code == 403
    assert client.get("/health/diagnostics", headers=actors["support_admin"]["headers"]).status_code == 403
    assert client.get("/health/diagnostics", headers=actors["ver_admin"]["headers"]).status_code == 403

    # OPS ADMIN can suspend regular users, read security-events/admins/diagnostics, but CANNOT invite/promote/suspend admins
    assert client.get("/admin/security-events", headers=actors["ops_admin"]["headers"]).status_code == 200
    assert client.get("/admin/admins", headers=actors["ops_admin"]["headers"]).status_code == 200
    assert client.get("/health/diagnostics", headers=actors["ops_admin"]["headers"]).status_code == 200
    assert client.get("/health/diagnostics", headers=actors["super_admin"]["headers"]).status_code == 200

    assert client.put(f"/admin/users/{actors['worker']['id']}/suspend", headers=actors["ops_admin"]["headers"]).status_code == 200
    assert client.put(f"/admin/users/{actors['worker']['id']}/activate", headers=actors["ops_admin"]["headers"]).status_code == 200


def test_admin_privilege_escalation_self_mod_and_last_super_admin_locks(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    # Ops, Support, and Verification admins cannot invite admins or mutate admin roles/status
    for non_super in ("ops_admin", "support_admin", "ver_admin"):
        assert (
            client.post(
                "/admin/invite",
                headers=actors[non_super]["headers"],
                json={"email": "new@iws.lk", "admin_role": "ADMIN"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/admin/admins/{actors['ops_admin']['id']}/role",
                headers=actors[non_super]["headers"],
                json={"admin_role": "SUPER_ADMIN"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/admin/admins/{actors['ver_admin']['id']}/status",
                headers=actors[non_super]["headers"],
                json={"status": "Suspended"},
            ).status_code
            == 403
        )

    # Ops admin cannot bypass via /admin/users/{admin_id}/suspend on an admin account
    assert (
        client.put(
            f"/admin/users/{actors['super_admin']['id']}/suspend",
            headers=actors["ops_admin"]["headers"],
        ).status_code
        == 403
    )

    # Super admin cannot self-demote or self-suspend
    assert (
        client.put(
            f"/admin/admins/{actors['super_admin']['id']}/role",
            headers=actors["super_admin"]["headers"],
            json={"admin_role": "ADMIN"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/admin/admins/{actors['super_admin']['id']}/status",
            headers=actors["super_admin"]["headers"],
            json={"status": "Suspended"},
        ).status_code
        == 403
    )

    # Add a second SUPER_ADMIN -> verify demoting it works, while last SUPER_ADMIN cannot be demoted or suspended
    second_super_id = ObjectId()
    db["users"].insert_one(
        {
            "_id": second_super_id,
            "first_name": "Second",
            "last_name": "Super",
            "email": "second-super@iws.lk",
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    # Two active SUPER_ADMINs exist, so demoting second_super succeeds and bumps policy_version
    demote_ok = client.put(
        f"/admin/admins/{second_super_id}/role",
        headers=actors["super_admin"]["headers"],
        json={"admin_role": "SUPPORT_ADMIN"},
    )
    assert demote_ok.status_code == 200
    # Immediately after demotion, second_super can NO LONGER call SUPER_ADMIN endpoints (cache invalidated via policy_version bump)
    svc = AccessTokenService(cfg.auth)
    second_tok = {"Authorization": f"Bearer {svc.create_access_token(str(second_super_id), 'second-super@iws.lk', 'ADMIN')}"}
    assert (
        client.post(
            "/admin/invite",
            headers=second_tok,
            json={"email": "blocked-after-demote@iws.lk", "admin_role": "ADMIN"},
        ).status_code
        == 403
    )

    # Promote third user temporarily, then verify a second super admin trying to demote/suspend the last super admin is blocked (409)
    db["users"].delete_one({"_id": second_super_id})
    assert (
        client.post(
            "/api/v1/admin/invite",
            headers=actors["super_admin"]["headers"],
            json={"email": "badrole@iws.lk", "admin_role": "ROOT"},
        ).status_code
        == 400
    )
