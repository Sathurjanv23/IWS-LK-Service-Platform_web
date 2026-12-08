"""Integration tests for composition root app factory and DI overrides."""

import mongomock
from fastapi import Depends
from fastapi.testclient import TestClient

from app.bootstrap.app_factory import create_app
from app.bootstrap.providers import get_actor_context, get_identity_profile_service, get_settings
from app.core.settings import build_settings
from app.database import get_db
from app.infrastructure.database.mongo import MongoDatabaseManager
from app.shared.context import ActorContext


def test_isolated_app_construction_and_di_overrides():
    isolated_cfg = build_settings({
        "APP_ENV": "testing",
        "SECRET_KEY": "x" * 64,
        "ALLOWED_ORIGINS": "http://localhost:5173",
    })
    mock_mgr = MongoDatabaseManager(
        isolated_cfg.database,
        client_factory=lambda *args, **kwargs: mongomock.MongoClient(),
    )
    isolated_app = create_app(isolated_cfg, mock_mgr, init_db_on_startup=False)
    mock_db = mock_mgr.get_database()
    uid = mock_db["users"].insert_one({
        "email": "di@iws.lk",
        "first_name": "DI",
        "last_name": "Test",
        "role": "CLIENT",
        "status": "Active",
        "password": "hashed-secret-never-exposed",
    }).inserted_id

    @isolated_app.get("/_test/di-profile")
    def _di_probe(
        actor: ActorContext = Depends(get_actor_context),
        svc=Depends(get_identity_profile_service),
    ):
        return svc.get_profile(actor)

    isolated_app.dependency_overrides[get_db] = lambda: mock_db
    isolated_app.dependency_overrides[get_settings] = lambda: isolated_cfg
    isolated_app.dependency_overrides[get_actor_context] = lambda: ActorContext(user_id=str(uid), role="CLIENT")

    with TestClient(isolated_app) as client:
        res = client.get("/_test/di-profile")
        assert res.status_code == 200
        assert res.json()["email"] == "di@iws.lk"
        assert "password" not in res.json()
