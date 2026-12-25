"""Contract tests for authorization FastAPI DI providers and ActorContext enrichment (Task 017)."""

from __future__ import annotations

from datetime import datetime, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.bootstrap.providers import (
    get_actor_context,
    get_authorization_engine,
    get_authorization_resolver,
    get_policy_principal,
    get_settings,
    require_any_permission,
    require_permission,
)
from app.core.settings import build_settings
from app.database import get_db
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes
from app.infrastructure.database.repositories import MongoRoleGrantRepository
from app.modules.authorization import (
    GrantEffect,
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    RoleGrantEntity,
    RoleId,
)
from app.shared.context import ActorContext
from app.utils.auth import get_current_user
from fastapi import Depends
from fastapi.testclient import TestClient


def _build_isolated_app():
    cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": "z" * 64,
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    mock_mgr = MongoDatabaseManager(
        cfg.database,
        client_factory=lambda *args, **kwargs: mongomock.MongoClient(),
    )
    app = create_app(cfg, mock_mgr, init_db_on_startup=False)
    db = mock_mgr.get_database()
    ensure_indexes(db)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: cfg
    return app, db


def test_require_permission_enforces_roles_explicit_grants_and_denies() -> None:
    app, db = _build_isolated_app()
    current_user_holder = {
        "_id": "u-biz-1",
        "email": "biz@iws.lk",
        "role": "BUSINESS",
        "status": "Active",
    }
    app.dependency_overrides[get_current_user] = lambda: current_user_holder

    @app.get("/_test/authz/create-task")
    def _create_task_probe(
        decision: PolicyDecision = Depends(require_permission(Permission.TASK_CREATE)),
        actor: ActorContext = Depends(get_actor_context),
        principal: PolicyPrincipal = Depends(get_policy_principal),
    ):
        return {
            "allowed": decision.allowed,
            "role": actor.role,
            "has_task_create": actor.has_permission(Permission.TASK_CREATE.value),
            "policy_version": principal.policy_version,
        }

    @app.get("/_test/authz/admin-or-worker")
    def _any_probe(
        decision: PolicyDecision = Depends(
            require_any_permission(
                (Permission.ADMIN_DASHBOARD_READ, Permission.WORKER_DASHBOARD_READ)
            )
        ),
    ):
        return {"allowed": decision.allowed}

    with TestClient(app) as client:
        # BUSINESS user gets CLIENT permission parity via PolicyPrincipal & ActorContext
        res = client.get("/_test/authz/create-task")
        assert res.status_code == 200
        assert res.json()["allowed"] is True
        assert res.json()["has_task_create"] is True

        # BUSINESS user denied on worker/admin union dependency (HTTP 403)
        denied = client.get("/_test/authz/admin-or-worker")
        assert denied.status_code == 403
        assert db["authz_audit_logs"].count_documents({"decision_outcome": "deny"}) == 1

        # Grant explicit SUPPORT_ADMIN role and bump policy_version -> cache refreshes automatically
        grant_repo = MongoRoleGrantRepository(db)
        grant_repo.create_grant(
            RoleGrantEntity(
                grant_id="di-grant-1",
                user_id="u-biz-1",
                effect=GrantEffect.ALLOW,
                role_id=RoleId.SUPPORT_ADMIN,
                created_at=datetime(2026, 12, 25, 17, 0, tzinfo=timezone.utc),
            )
        )
        db["authz_policy_meta"].update_one(
            {"meta_key": "global_policy"},
            {"$set": {"policy_version": 2}},
            upsert=True,
        )

        allowed_after_grant = client.get("/_test/authz/admin-or-worker")
        assert allowed_after_grant.status_code == 200
        assert allowed_after_grant.json()["allowed"] is True

        # Verify engine and resolver providers are wired cleanly
        assert get_authorization_engine() is not None
        assert get_authorization_resolver is not None
