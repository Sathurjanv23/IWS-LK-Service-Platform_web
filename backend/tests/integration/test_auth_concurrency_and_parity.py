"""Integration tests for concurrent refresh rotation, cookie security flags, and /api/v1 parity."""

from concurrent.futures import ThreadPoolExecutor

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.security import security_alerts
from app.modules.identity.session_domain import SessionStatus
from app.routes import admin_routes, auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    client = mongomock.MongoClient()
    db = client["iws_concurrency_parity_test"]
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "concurrency-parity-secret-key-at-least-64-chars-long-value",
            "OTP_PEPPER": "concurrency-parity-otp-pepper-value-for-testing",
            "AUTH_RATE_LIMIT_LOGIN_IP": "200",
            "AUTH_RATE_LIMIT_LOGIN_ACCOUNT": "200",
            "AUTH_RATE_LIMIT_REFRESH": "200",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )

    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "tokens_collection", db["tokens"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])

    import app.database as app_db

    monkeypatch.setattr(app_db, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])
    monkeypatch.setattr(app_db, "notifications_collection", db["notifications"])
    monkeypatch.setattr(app_db.db_manager, "get_database", lambda: db)
    monkeypatch.setattr(security_alerts, "send_email", lambda *_a, **_k: True)

    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Kasun",
            "last_name": "Perera",
            "email": "parity@iws.lk",
            "normalized_email": "parity@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "password": hash_password("ParityStrong!2026"),
            "password_scheme": "argon2id",
        }
    )
    return db, cfg, create_app(custom_settings=cfg)


def test_concurrent_refresh_rotation_detects_replay_and_compromises_family(monkeypatch):
    db, cfg, app = _build_env(monkeypatch)
    login_client = TestClient(app)
    login_res = login_client.post(
        "/auth/login",
        json={"email": "parity@iws.lk", "password": "ParityStrong!2026"},
    )
    assert login_res.status_code == 200
    sid = login_res.json()["session_id"]
    stale_refresh = login_client.cookies.get(cfg.cookies.refresh_cookie_name) or ""
    stale_csrf = login_client.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    assert stale_refresh and stale_csrf

    def _attempt_refresh(_idx: int) -> tuple[int, str | None]:
        worker = TestClient(app)
        worker.cookies.set(cfg.cookies.refresh_cookie_name, stale_refresh)
        worker.cookies.set(cfg.cookies.csrf_cookie_name, stale_csrf)
        r = worker.post(
            "/api/v1/auth/refresh",
            headers={"X-CSRF-Token": stale_csrf, "Origin": "http://localhost:5173"},
        )
        return r.status_code, r.cookies.get(cfg.cookies.refresh_cookie_name)

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(_attempt_refresh, range(6)))

    codes = [code for code, _ in outcomes]
    # At most 1 rotation + 1 grace-window retry succeed; remaining concurrent replays trigger reuse cascade -> 401
    assert 1 <= codes.count(200) <= 2
    assert codes.count(401) >= 4

    sess = MongoSessionRepository(db).get_by_id(sid)
    assert sess is not None
    assert sess.status == SessionStatus.COMPROMISED

    # Any rotated refresh cookie captured during the race must also be rejected once family is compromised
    for code, rotated_cookie in outcomes:
        if code == 200 and rotated_cookie and rotated_cookie != stale_refresh:
            probe = TestClient(app)
            probe.cookies.set(cfg.cookies.refresh_cookie_name, rotated_cookie)
            probe.cookies.set(cfg.cookies.csrf_cookie_name, stale_csrf)
            assert (
                probe.post(
                    "/auth/refresh",
                    headers={"X-CSRF-Token": stale_csrf, "Origin": "http://localhost:5173"},
                ).status_code
                == 401
            )


def test_legacy_and_v1_auth_route_parity_and_cookie_security_headers(monkeypatch):
    _, cfg, app = _build_env(monkeypatch)
    client = TestClient(app)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "parity@iws.lk", "password": "ParityStrong!2026"},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["access_token"] == body["token"]

    set_cookies = login.headers.get_list("set-cookie")
    joined = "\n".join(set_cookies).lower()
    assert cfg.cookies.access_cookie_name in joined
    assert cfg.cookies.refresh_cookie_name in joined
    assert cfg.cookies.csrf_cookie_name in joined
    assert "httponly" in joined
    assert "samesite=lax" in joined

    # Legacy and /api/v1 endpoints agree cleanly on session & activity state
    assert client.get("/auth/me").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.get("/auth/sessions").json()["total"] == 1
    assert client.get("/api/v1/auth/sessions").json()["total"] == 1
    assert client.get("/api/v1/auth/security-activity").status_code == 200

    csrf_val = client.cookies.get(cfg.cookies.csrf_cookie_name) or ""
    out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_val, "Origin": "http://localhost:5173"},
    )
    assert out.status_code == 200
    assert client.get("/auth/me").status_code == 401
