"""Integration tests for user_routes and IdentityProfileService authorization (Task 019)."""

from __future__ import annotations

import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.identity.application import IdentityProfileService, UpdateUserProfileCommand
from app.routes import user_routes
from app.shared.context import ActorContext
from app.shared.errors import AuthorizationError
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "user-authz-test-secret-key-at-least-64-characters-long-here",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(user_routes, "users_collection", db["users"])
    monkeypatch.setattr(user_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(user_routes, "applications_collection", db["applications"])
    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def test_identity_profile_service_enforces_self_admin_ownership_and_status() -> None:
    class Repo:
        def __init__(self) -> None:
            self.rows = {
                "u1": {"id": "u1", "email": "u1@iws.lk", "first_name": "Kavi", "status": "Active"},
                "u2": {"id": "u2", "email": "u2@iws.lk", "first_name": "Nimal", "status": "Active"},
            }

        def get_by_id(self, user_id: str):
            return self.rows.get(user_id)

        def get_by_email(self, email: str):
            return None

        def update_profile(self, user_id: str, fields):
            self.rows[user_id].update(fields)
            return self.rows[user_id]

    svc = IdentityProfileService(Repo())
    biz = ActorContext(user_id="u1", role="BUSINESS")
    assert svc.get_profile(biz)["first_name"] == "Kavi"

    # Cross-user access denied cleanly even if target_user_id specified
    with pytest.raises(AuthorizationError):
        svc.get_profile(biz, target_user_id="u2")
    with pytest.raises(AuthorizationError):
        svc.update_profile(biz, UpdateUserProfileCommand(first_name="Hack"), target_user_id="u2")

    # Suspended user blocked fail closed
    suspended = ActorContext(user_id="u1", role="CLIENT", status="Suspended")
    with pytest.raises(AuthorizationError):
        svc.get_profile(suspended)

    # Admin permitted via ADMIN_OR_SELF
    admin = ActorContext(user_id="a1", role="ADMIN")
    assert svc.get_profile(admin, target_user_id="u2")["first_name"] == "Nimal"


def test_user_routes_enforce_business_dashboard_parity_and_subrole_boundaries(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    svc = AccessTokenService(cfg.auth)

    users = {}
    for label, role, admin_role in (
        ("client", "CLIENT", None),
        ("business", "BUSINESS", None),
        ("worker", "WORKER", None),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN"),
        ("super_admin", "ADMIN", "SUPER_ADMIN"),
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
            "token": svc.create_access_token(str(uid), doc["email"], role),
        }

    # Seed tasks owned by BUSINESS user and another CLIENT user
    db["tasks"].insert_one({"client_id": users["business"]["id"], "status": "OPEN"})
    db["tasks"].insert_one({"client_id": users["client"]["id"], "status": "OPEN"})

    # BUSINESS user now accesses /user/dashboard/client (previously locked out with 403) scoped to own tasks
    biz_dash = client.get(
        "/user/dashboard/client",
        headers={"Authorization": f"Bearer {users['business']['token']}"},
    )
    assert biz_dash.status_code == 200
    assert biz_dash.json()["stats"]["tasksPosted"] == 1

    # BUSINESS blocked from worker dashboard; WORKER blocked from client dashboard; VERIFICATION_ADMIN blocked from both
    assert (
        client.get(
            "/user/dashboard/worker",
            headers={"Authorization": f"Bearer {users['business']['token']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/user/dashboard/client",
            headers={"Authorization": f"Bearer {users['worker']['token']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/user/dashboard/client",
            headers={"Authorization": f"Bearer {users['ver_admin']['token']}"},
        ).status_code
        == 403
    )

    # SUPER_ADMIN sees full platform aggregate count across both owners
    super_dash = client.get(
        "/api/v1/user/dashboard/client",
        headers={"Authorization": f"Bearer {users['super_admin']['token']}"},
    )
    assert super_dash.status_code == 200
    assert super_dash.json()["stats"]["tasksPosted"] == 2
