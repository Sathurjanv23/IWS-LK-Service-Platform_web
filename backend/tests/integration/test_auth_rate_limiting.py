"""Integration & security tests for Task 036 MongoDB distributed auth rate limiting."""

from datetime import datetime, timedelta, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import build_settings
from app.infrastructure.database.mongo import MongoDatabaseManager
from app.infrastructure.database.repositories import MongoAuthRateLimiter
from app.modules.identity import rate_limit as rate_limit_module
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from fastapi.testclient import TestClient


def test_mongo_rate_limiter_enforces_across_isolated_app_workers_and_hashes_keys(monkeypatch):
    shared_client = mongomock.MongoClient()
    shared_db = shared_client.db
    shared_db["users"].insert_one(
        {
            "email": "ratelimit@iws.lk",
            "normalized_email": "ratelimit@iws.lk",
            "password": hash_password("RateLimit!2026Long"),
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", shared_db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", shared_db["users"])
    monkeypatch.setattr(
        rate_limit_module,
        "_current_utc",
        lambda: datetime(2026, 12, 10, 4, 0, 10, tzinfo=timezone.utc),
    )

    cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": "r" * 64,
            "AUTH_RATE_LIMIT_WINDOW_SECONDS": "60",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "3",
            "AUTH_RATE_LIMIT_LOGIN_IP": "20",
            "AUTH_RATE_LIMIT_RECOVERY_TARGET": "2",
        }
    )
    mgr = MongoDatabaseManager(cfg.database, client_factory=lambda *a, **kw: shared_client)

    # Two distinct FastAPI worker instances sharing the same MongoDB database
    worker_a = TestClient(create_app(cfg, mgr, init_db_on_startup=False))
    worker_b = TestClient(create_app(cfg, mgr, init_db_on_startup=False))

    # Consume 3 login attempts distributed across worker_a and worker_b from distinct IPs
    for idx, client in enumerate((worker_a, worker_b, worker_a)):
        r = client.post(
            "/auth/login",
            json={"email": "ratelimit@iws.lk", "password": "wrong-password"},
            headers={"X-Forwarded-For": f"203.0.113.{10 + idx}"},
        )
        assert r.status_code == 401

    # 4th attempt on worker_b from yet another IP still hits shared per-account limit -> 429
    blocked = worker_b.post(
        "/api/v1/auth/login",
        json={"email": "ratelimit@iws.lk", "password": "wrong-password"},
        headers={"X-Forwarded-For": "203.0.113.99"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1

    # Persisted buckets never contain raw email or raw IP strings
    buckets = list(shared_db["auth_rate_limits"].find({}))
    assert len(buckets) >= 1
    assert "ratelimit@iws.lk" not in str(buckets)
    assert "203.0.113.99" not in str(buckets)

    # Recovery budget enforced independently
    assert worker_a.post("/auth/forgot-password", json={"email": "ratelimit@iws.lk"}).status_code == 200
    assert worker_b.post("/auth/forgot-password", json={"email": "ratelimit@iws.lk"}).status_code == 200
    rec_blocked = worker_a.post("/auth/forgot-password", json={"email": "ratelimit@iws.lk"})
    assert rec_blocked.status_code == 429


def test_rate_limit_window_resets_when_time_advances():
    db = mongomock.MongoClient().db
    svc = AuthRateLimitService(MongoAuthRateLimiter(db))
    policy = RateLimitPolicy("otp_target", max_attempts=2, window_seconds=60)
    t0 = datetime(2026, 12, 10, 4, 0, 10, tzinfo=timezone.utc)

    svc.enforce([(policy, "user@iws.lk")], now=t0)
    svc.enforce([(policy, "user@iws.lk")], now=t0 + timedelta(seconds=10))
    svc.enforce([(policy, "user@iws.lk")], now=t0 + timedelta(seconds=61))
