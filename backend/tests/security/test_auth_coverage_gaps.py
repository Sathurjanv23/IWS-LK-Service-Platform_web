"""High-risk security, RBAC authorization, and production configuration regression tests."""

import mongomock
import pytest
from app.config import settings
from app.core.settings import build_settings
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from jose import jwt
from main import app


def _make_client_with_role(monkeypatch, role: str) -> tuple[TestClient, str]:
    db = mongomock.MongoClient().db
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "email": f"{role.lower()}@example.com",
            "role": role,
            "status": "Active",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    token = auth_utils.create_access_token(str(uid), f"{role.lower()}@example.com", role)
    return TestClient(app), token


def test_role_based_access_rejects_unprivileged_roles_and_anonymous(monkeypatch):
    client, client_token = _make_client_with_role(monkeypatch, "CLIENT")

    assert client.get("/admin/dashboard").status_code == 401
    assert client.get("/worker/profile").status_code == 401

    headers = {"Authorization": f"Bearer {client_token}"}
    assert client.get("/admin/dashboard", headers=headers).status_code == 403
    assert client.get("/worker/profile", headers=headers).status_code == 403


def test_alg_none_or_unsupported_jwt_algorithm_rejected():
    client = TestClient(app)
    unsigned_token = jwt.encode(
        {"sub": "507f1f77bcf86cd799439011", "exp": 9999999999},
        settings.SECRET_KEY,
        algorithm="HS512",
    )
    res = client.get("/user/profile", headers={"Authorization": f"Bearer {unsigned_token}"})
    assert res.status_code == 401


def test_production_settings_enforce_otp_pepper_and_algorithm_allowlist():
    valid_key = "k" * 64
    with pytest.raises(ValueError, match="OTP_PEPPER"):
        build_settings({"APP_ENV": "production", "SECRET_KEY": valid_key})

    with pytest.raises(ValueError, match="Unsupported JWT algorithm"):
        build_settings(
            {
                "APP_ENV": "production",
                "SECRET_KEY": valid_key,
                "OTP_PEPPER": "p" * 64,
                "ALGORITHM": "none",
            }
        )
