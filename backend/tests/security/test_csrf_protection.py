"""Security regression tests for Origin validation, CSRF double-submit, and CORS headers."""

from app.bootstrap.app_factory import create_app
from app.core.settings import build_settings
from fastapi.testclient import TestClient
from main import app as main_app


def _build_csrf_test_client(*, allowed_origins: str = "http://localhost:5173") -> TestClient:
    cfg = build_settings(
        env_map={
            "SECRET_KEY": "a" * 64,
            "ALLOWED_ORIGINS": allowed_origins,
        }
    )
    app = create_app(custom_settings=cfg, init_db_on_startup=False)

    @app.post("/_csrf-probe")
    async def _probe_post():
        return {"ok": True}

    @app.get("/_csrf-probe")
    async def _probe_get():
        return {"ok": True}

    return TestClient(app)


def test_cors_preflight_allows_csrf_header_on_allowed_origin():
    client = TestClient(main_app)
    resp = client.options(
        "/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-CSRF-Token",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert resp.headers.get("access-control-allow-credentials") == "true"
    allowed = {h.strip().lower() for h in resp.headers.get("access-control-allow-headers", "").split(",")}
    assert "x-csrf-token" in allowed


def test_cookie_authenticated_post_without_csrf_rejected_with_403():
    client = _build_csrf_test_client()
    client.cookies.set("iws_refresh", "refresh-cookie-value")
    resp = client.post("/_csrf-probe", headers={"Origin": "http://localhost:5173"})
    assert resp.status_code == 403
    assert resp.json()["code"] == "csrf_validation_failed"
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert resp.headers.get("x-frame-options") == "DENY"


def test_cookie_authenticated_post_with_mismatched_csrf_rejected_with_403():
    client = _build_csrf_test_client()
    client.cookies.set("iws_access", "access-cookie-value")
    client.cookies.set("iws_csrf", "expected-csrf-secret")
    resp = client.post(
        "/_csrf-probe",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": "wrong-value"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "csrf_validation_failed"


def test_untrusted_or_null_origin_and_referer_rejected_with_403():
    client = _build_csrf_test_client()
    for bad_origin in ("https://evil.example", "null", "https://localhost:5173.evil.example"):
        resp = client.post("/_csrf-probe", headers={"Origin": bad_origin})
        assert resp.status_code == 403, f"expected 403 for Origin={bad_origin!r}"

    bad_ref = client.post("/_csrf-probe", headers={"Referer": "https://evil.example/attack.html"})
    assert bad_ref.status_code == 403


def test_valid_double_submit_csrf_and_trusted_origin_succeeds():
    client = _build_csrf_test_client(allowed_origins="https://app.iws.lk")
    client.cookies.set("iws_refresh", "refresh-cookie-value")
    client.cookies.set("iws_csrf", "csrf-pair-12345")
    resp = client.post(
        "/_csrf-probe",
        headers={"Origin": "https://App.IWS.LK:443", "X-CSRF-Token": "csrf-pair-12345"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_pure_bearer_post_without_cookies_passes_and_safe_get_skips_csrf():
    client = _build_csrf_test_client()
    bearer_resp = client.post(
        "/_csrf-probe",
        headers={"Authorization": "Bearer header.payload.sig"},
    )
    assert bearer_resp.status_code == 200

    client.cookies.set("iws_refresh", "refresh-cookie-value")
    get_resp = client.get("/_csrf-probe", headers={"Origin": "https://evil.example"})
    assert get_resp.status_code == 200


def test_pre_auth_login_enforces_origin_even_without_double_submit():
    client = TestClient(main_app)
    evil_login = client.post(
        "/auth/login",
        json={"email": "a@example.com", "password": "wrong-password"},
        headers={"Origin": "https://evil.example"},
    )
    assert evil_login.status_code == 403
    assert evil_login.json()["code"] == "csrf_validation_failed"
