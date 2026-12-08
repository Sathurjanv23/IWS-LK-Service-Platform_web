"""Contract tests verifying /api/v1 endpoints and legacy backward compatibility."""

import mongomock
from bson import ObjectId
from fastapi.testclient import TestClient

from app.bootstrap.app_factory import create_app
from app.bootstrap.providers import get_actor_context
from app.core.settings import build_settings
from app.database import get_db
from app.shared.context import ActorContext


def test_v1_and_legacy_routes_compatibility():
    cfg = build_settings({"APP_ENV": "testing", "SECRET_KEY": "k" * 64})
    test_app = create_app(cfg, init_db_on_startup=False)
    mock_db = mongomock.MongoClient().db
    uid = ObjectId()
    mock_db["users"].insert_one({
        "_id": uid,
        "email": "v1@iws.lk",
        "first_name": "V1",
        "last_name": "User",
        "role": "CLIENT",
        "status": "Active",
        "password": "hashed-secret-never-returned",
    })

    client = TestClient(test_app)
    # Unauthenticated rejected on both legacy and /api/v1
    assert client.get("/user/profile").status_code == 401
    assert client.get("/api/v1/user/profile").status_code == 401

    test_app.dependency_overrides[get_db] = lambda: mock_db
    test_app.dependency_overrides[get_actor_context] = lambda: ActorContext(user_id=str(uid), role="CLIENT")
    try:
        res_profile = client.get("/api/v1/user/profile")
        assert res_profile.status_code == 200
        assert res_profile.json()["email"] == "v1@iws.lk"
        assert "password" not in res_profile.json()

        created = client.post("/api/v1/tasks", json={
            "title": "Install ceiling fan",
            "description": "Bedroom wiring",
            "category": "Electrical",
            "district": "Colombo",
            "budget_lkr": 3500,
        })
        assert created.status_code == 201
        listing = client.get("/api/v1/tasks/available")
        assert listing.status_code == 200
        assert listing.json()["meta"]["total"] == 1
        assert listing.json()["items"][0]["title"] == "Install ceiling fan"
    finally:
        test_app.dependency_overrides.clear()
