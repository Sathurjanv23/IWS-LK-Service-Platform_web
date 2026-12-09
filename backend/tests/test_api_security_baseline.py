"""Regression tests for SEC-003 and SEC-004: JWT claims/TTL, algorithm pinning, and CORS policy."""

import jwt
import mongomock
from app.config import settings
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def test_access_token_claims_and_default_ttl():
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES <= 15
    token = auth_utils.create_access_token("507f1f77bcf86cd799439011", "a@b.com", "CLIENT")
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
        audience=settings.JWT_AUDIENCE,
        issuer=settings.JWT_ISSUER,
    )
    assert payload["sub"] == "507f1f77bcf86cd799439011"
    assert payload["iss"] == settings.JWT_ISSUER
    assert payload["aud"] == settings.JWT_AUDIENCE
    assert payload["token_use"] == "access"
    assert payload["jti"]
    assert "iat" in payload and "nbf" in payload and "exp" in payload


def test_tampered_and_missing_exp_tokens_rejected():
    client = TestClient(app)
    no_exp = jwt.encode({"sub": "507f1f77bcf86cd799439011"}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {no_exp}"}).status_code == 401

    wrong_secret = jwt.encode(
        {"sub": "507f1f77bcf86cd799439011", "exp": 9999999999},
        "wrong-secret-key-at-least-32-bytes",
        algorithm="HS256",
    )
    assert client.get("/user/profile", headers={"Authorization": f"Bearer {wrong_secret}"}).status_code == 401


def test_suspended_user_rejected_with_valid_token(monkeypatch):
    mock_db = mongomock.MongoClient().db
    uid = ObjectId()
    mock_db["users"].insert_one({
        "_id": uid,
        "email": "suspended@example.com",
        "role": "CLIENT",
        "status": "Suspended",
    })
    monkeypatch.setattr(auth_utils, "users_collection", mock_db["users"])
    token = auth_utils.create_access_token(str(uid), "suspended@example.com", "CLIENT")
    client = TestClient(app)
    res = client.get("/user/profile", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403


def test_cors_restricts_origins_methods_and_headers():
    client = TestClient(app)
    # Allowed origin preflight
    ok_res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert ok_res.headers.get("access-control-allow-methods") != "*"

    # Disallowed origin preflight
    bad_res = client.options(
        "/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in bad_res.headers
