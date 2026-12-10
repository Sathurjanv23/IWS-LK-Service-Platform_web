"""Integration & security tests for Task 035 explicit OAuth account linking & unlinking."""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import jwt
import mongomock
from app.config import settings
from app.routes import auth_routes
from app.utils import auth as auth_utils
from app.utils.auth import hash_password
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from main import app


def _setup_oauth(monkeypatch):
    db = mongomock.MongoClient().db
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = priv.public_key()
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(
        auth_routes.settings,
        "GOOGLE_CLIENT_ID",
        "test-google-client.apps.googleusercontent.com",
    )
    monkeypatch.setattr(auth_routes.settings, "GOOGLE_CLIENT_SECRET", "test-secret-placeholder")
    monkeypatch.setattr(auth_routes, "_google_jwk_resolver", lambda _tok: pub)
    return db, priv


def _sign_google(priv, *, nonce: str, sub: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": auth_routes.settings.GOOGLE_CLIENT_ID,
            "sub": sub,
            "email": email,
            "email_verified": True,
            "nonce": nonce,
            "iat": now,
            "exp": now + timedelta(minutes=10),
        },
        priv,
        algorithm="RS256",
        headers={"kid": "link-test"},
    )


def test_explicit_oauth_linking_and_unlinking_with_password_and_conflict_guards(monkeypatch):
    db, priv = _setup_oauth(monkeypatch)
    db["users"].insert_one(
        {
            "first_name": "Nimali",
            "last_name": "S",
            "email": "local@iws.lk",
            "normalized_email": "local@iws.lk",
            "password": hash_password("LocalAccount!2026"),
            "password_scheme": "argon2id",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    db["users"].insert_one(
        {
            "email": "already-linked@iws.lk",
            "normalized_email": "already-linked@iws.lk",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "google_id": "sub-claimed-by-other",
            "external_identities": [{"provider": "google", "provider_subject": "sub-claimed-by-other"}],
        }
    )

    client = TestClient(app)
    login = client.post("/auth/login", json={"email": "local@iws.lk", "password": "LocalAccount!2026"})
    assert login.status_code == 200
    csrf_val = login.cookies.get(settings.cookies.csrf_cookie_name)

    # Initially no providers linked
    links_before = client.get("/auth/oauth/links")
    assert links_before.status_code == 200
    assert links_before.json()["has_password"] is True
    assert links_before.json()["providers"] == []

    # Step 1: Attempt linking a Google account already owned by another user -> conflict redirect
    s_conflict = client.post(
        "/api/v1/auth/oauth/google/link-url",
        headers={"X-CSRF-Token": csrf_val},
    )
    assert s_conflict.status_code == 200
    q_conf = parse_qs(urlparse(s_conflict.json()["url"]).query)
    monkeypatch.setattr(
        auth_routes,
        "_exchange_google_code",
        lambda cfg, *, code, pkce_verifier: {
            "id_token": _sign_google(
                priv, nonce=q_conf["nonce"][0], sub="sub-claimed-by-other", email="already-linked@iws.lk"
            )
        },
    )
    cb_conf = client.get(
        f"/auth/google/callback?code=c1&state={q_conf['state'][0]}",
        follow_redirects=False,
    )
    assert "oauth_link=conflict" in cb_conf.headers["location"]

    # Step 2: Explicit opt-in link of user's personal Google identity (even with different Gmail)
    s_ok = client.post("/auth/oauth/google/link-url", headers={"X-CSRF-Token": csrf_val})
    q_ok = parse_qs(urlparse(s_ok.json()["url"]).query)
    monkeypatch.setattr(
        auth_routes,
        "_exchange_google_code",
        lambda cfg, *, code, pkce_verifier: {
            "id_token": _sign_google(
                priv, nonce=q_ok["nonce"][0], sub="sub-local-linked", email="nimali.gmail@gmail.com"
            )
        },
    )
    cb_ok = client.get(
        f"/auth/google/callback?code=c2&state={q_ok['state'][0]}",
        follow_redirects=False,
    )
    assert "oauth_link=success" in cb_ok.headers["location"]

    links_after = client.get("/api/v1/auth/oauth/links")
    assert links_after.status_code == 200
    assert len(links_after.json()["providers"]) == 1
    assert links_after.json()["providers"][0]["provider"] == "google"

    # Unlink requires CSRF with cookie auth and succeeds because user has a local password
    assert client.delete("/auth/oauth/links/google").status_code == 403
    unlinked = client.delete(
        "/api/v1/auth/oauth/links/google",
        headers={"X-CSRF-Token": csrf_val},
    )
    assert unlinked.status_code == 200
    assert client.get("/auth/oauth/links").json()["providers"] == []


def test_unlink_blocks_sole_auth_factor_and_admin_linking(monkeypatch):
    db, priv = _setup_oauth(monkeypatch)
    # Google-only user without local password or passkey cannot unlink Google (prevents self-lockout)
    client = TestClient(app)
    s_login = client.get("/auth/google/url").json()["url"]
    q = parse_qs(urlparse(s_login).query)
    monkeypatch.setattr(
        auth_routes,
        "_exchange_google_code",
        lambda cfg, *, code, pkce_verifier: {
            "id_token": _sign_google(priv, nonce=q["nonce"][0], sub="sole-sub", email="sole@iws.lk")
        },
    )
    cb = client.get(f"/auth/google/callback?code=c3&state={q['state'][0]}", follow_redirects=False)
    oauth_code = parse_qs(urlparse(cb.headers["location"]).query)["oauth_code"][0]
    exch = client.post("/auth/oauth/exchange", json={"code": oauth_code})
    assert exch.status_code == 200
    csrf_val = exch.cookies.get(settings.cookies.csrf_cookie_name)

    blocked = client.delete("/auth/oauth/links/google", headers={"X-CSRF-Token": csrf_val})
    assert blocked.status_code == 400
    assert "only sign-in method" in blocked.json()["detail"].lower()

    # Privileged admin blocked from OAuth linking
    db["users"].insert_one(
        {
            "email": "admin-nolink@iws.lk",
            "normalized_email": "admin-nolink@iws.lk",
            "password": hash_password("AdminStrong!2026"),
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    admin_c = TestClient(app)
    al = admin_c.post("/auth/admin/login", json={"email": "admin-nolink@iws.lk", "password": "AdminStrong!2026"})
    assert (
        admin_c.post(
            "/auth/oauth/google/link-url",
            headers={"X-CSRF-Token": al.cookies.get(settings.cookies.csrf_cookie_name)},
        ).status_code
        == 403
    )
