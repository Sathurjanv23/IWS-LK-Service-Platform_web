"""Integration tests for /health, /health/live, /health/ready, /health/startup, and /health/diagnostics."""

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import build_settings
from app.infrastructure.database.mongo import MongoDatabaseManager
from app.utils.auth import get_current_user
from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure


def test_health_live_ready_and_unready_database_scenarios():
    cfg = build_settings({"APP_ENV": "testing", "SECRET_KEY": "k" * 64})
    healthy_mgr = MongoDatabaseManager(cfg.database, client_factory=lambda *a, **kw: mongomock.MongoClient())
    healthy_app = create_app(cfg, healthy_mgr, init_db_on_startup=False)
    c1 = TestClient(healthy_app)

    assert c1.get("/health").status_code == 200
    assert c1.get("/health/live").json()["status"] == "alive"
    assert c1.get("/health/startup").json()["status"] == "started"
    assert c1.get("/health/ready").status_code == 200
    assert c1.get("/health/diagnostics").status_code == 401

    healthy_app.dependency_overrides[get_current_user] = lambda: {"_id": "a1", "role": "ADMIN"}
    diag = c1.get("/health/diagnostics")
    assert diag.status_code == 200
    diag_body = diag.json()
    assert diag_body["config"]["secret_key"] == "***REDACTED***"
    assert diag_body["multi_tenant"] == {
        "available": True,
        "total_organizations": 0,
        "active_organizations": 0,
        "active_memberships": 0,
        "orphan_summary": {
            "unscoped_tasks": 0,
            "unscoped_applications": 0,
            "unscoped_private_files": 0,
        },
    }

    class DownClient:
        class admin:
            @staticmethod
            def command(_):
                raise ConnectionFailure("mongodb://secret:pass@internal:27017")
        def close(self):
            pass

    down_mgr = MongoDatabaseManager(cfg.database, client_factory=lambda *a, **kw: DownClient())
    down_app = create_app(cfg, down_mgr, init_db_on_startup=False)
    c2 = TestClient(down_app)

    # Liveness stays 200 even when database is down
    assert c2.get("/health/live").status_code == 200
    # Readiness returns 503 without leaking connection string
    unready = c2.get("/health/ready")
    assert unready.status_code == 503
    assert unready.json()["checks"]["database"] == "unavailable"
    assert "internal:27017" not in unready.text
    assert "secret:pass" not in unready.text
