"""Integration and security tests for Task 034 hardened Google OIDC login and exchange."""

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


def _setup_oauth_env(monkeypatch):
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


def _sign_google_assertion(priv, *, nonce: str, sub: str, email: str, email_verified: bool = True) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": auth_routes.settings.GOOGLE_CLIENT_ID,
            "sub": sub,
            "email": email,
            "email_verified": email_verified,
            "given_name": "Nimali",
            "family_name": "Perera",
            "picture": "https://lh3.googleusercontent.com/pic.png",
            "nonce": nonce,
            "iat": now,
            "exp": now + timedelta(minutes=10),
        },
        priv,
        algorithm="RS256",
        headers={"kid": "test-g1"},
    )


def test_google_oauth_pkce_state_exchange_creates_session_without_url_jwt(monkeypatch):
    db, priv = _setup_oauth_env(monkeypatch)
    client = TestClient(app)

    start = client.get("/auth/google/url")
    assert start.status_code == 200
    auth_url = start.json()["url"]
    query = parse_qs(urlparse(auth_url).query)
    state = query["state"][0]
    nonce = query["nonce"][0]
    assert query["code_challenge_method"][0] == "S256"
    assert client.cookies.get("iws_oauth_tx")

    captured_verifiers: list[str] = []

    def fake_exchange(cfg, *, code: str, pkce_verifier: str) -> dict:
        captured_verifiers.append(pkce_verifier)
        return {
            "id_token": _sign_google_assertion(
                priv,
                nonce=nonce,
                sub="google-sub-001",
                email="oauth.new@iws.lk",
            )
        }

    monkeypatch.setattr(auth_routes, "_exchange_google_code", fake_exchange)

    cb = client.get(
        f"/auth/google/callback?code=auth-code-123&state={state}",
        follow_redirects=False,
    )
    assert cb.status_code == 307
    location = cb.headers["location"]
    assert "token=" not in location
    assert "eyJ" not in location
    assert "oauth_code=" in location
    assert len(captured_verifiers) == 1 and len(captured_verifiers[0]) >= 43

    oauth_code = parse_qs(urlparse(location).query)["oauth_code"][0]

    # Callback state cannot be replayed
    replay_cb = client.get(
        f"/auth/google/callback?code=auth-code-123&state={state}",
        follow_redirects=False,
    )
    assert replay_cb.status_code == 307
    assert "error=google_state_invalid" in replay_cb.headers["location"]

    # Frontend exchanges single-use opaque oauth_code for cookies + access JWT
    exch = client.post("/api/v1/auth/oauth/exchange", json={"code": oauth_code})
    assert exch.status_code == 200
    body = exch.json()
    assert body["session_id"]
    assert body["user"]["email"] == "oauth.new@iws.lk"
    assert client.cookies.get(settings.cookies.refresh_cookie_name)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}).status_code == 200

    sess = db["auth_sessions"].find_one({"session_id": body["session_id"]})
    assert sess["amr"] == ["federated", "google"]

    # Replaying oauth_code fails closed
    assert client.post("/auth/oauth/exchange", json={"code": oauth_code}).status_code == 401


def test_google_oauth_blocks_csrf_unlinked_password_takeover_and_admin_accounts(monkeypatch):
    db, priv = _setup_oauth_env(monkeypatch)
    db["users"].insert_one(
        {
            "email": "local-victim@iws.lk",
            "normalized_email": "local-victim@iws.lk",
            "password": hash_password("LocalPassword!2026"),
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    db["users"].insert_one(
        {
            "email": "sec-admin@iws.lk",
            "normalized_email": "sec-admin@iws.lk",
            "password": hash_password("AdminPassword!2026"),
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )

    client = TestClient(app)
    s1 = client.get("/auth/google/url").json()["url"]
    q1 = parse_qs(urlparse(s1).query)
    state1, nonce1 = q1["state"][0], q1["nonce"][0]

    # Cross-browser CSRF attempt without iws_oauth_tx cookie -> rejected cleanly
    no_cookie = TestClient(app).get(
        f"/auth/google/callback?code=c1&state={state1}",
        follow_redirects=False,
    )
    assert "error=google_state_invalid" in no_cookie.headers["location"]

    # Local password account collision -> oauth_link_required
    monkeypatch.setattr(
        auth_routes,
        "_exchange_google_code",
        lambda cfg, *, code, pkce_verifier: {
            "id_token": _sign_google_assertion(
                priv, nonce=nonce1, sub="attacker-sub", email="local-victim@iws.lk"
            )
        },
    )
    takeover = client.get(
        f"/auth/google/callback?code=c2&state={state1}",
        follow_redirects=False,
    )
    assert "error=oauth_link_required" in takeover.headers["location"]
    assert db["users"].find_one({"email": "local-victim@iws.lk"}).get("google_id") is None

    # Privileged admin email collision -> oauth_admin_blocked
    s2 = client.get("/auth/google/url").json()["url"]
    q2 = parse_qs(urlparse(s2).query)
    state2, nonce2 = q2["state"][0], q2["nonce"][0]
    monkeypatch.setattr(
        auth_routes,
        "_exchange_google_code",
        lambda cfg, *, code, pkce_verifier: {
            "id_token": _sign_google_assertion(
                priv, nonce=nonce2, sub="attacker-admin-sub", email="sec-admin@iws.lk"
            )
        },
    )
    admin_blk = client.get(
        f"/auth/google/callback?code=c3&state={state2}",
        follow_redirects=False,
    )
    assert "error=oauth_admin_blocked" in admin_blk.headers["location"]
