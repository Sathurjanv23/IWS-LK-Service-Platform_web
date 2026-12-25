"""OpenAPI contract & /api/v1 parity tests for FEAT-005 authorization endpoints (Task 029)."""

from __future__ import annotations

import mongomock
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

AUTHZ_CONTRACT_ROUTES: dict[str, set[str]] = {
    "/auth/me/permissions": {"GET"},
    "/admin/authz/catalog": {"GET"},
    "/admin/authz/grants": {"GET", "POST"},
    "/admin/authz/grants/{grant_id}": {"DELETE"},
    "/admin/authz/users/{target_user_id}": {"GET"},
    "/admin/authz/audit": {"GET"},
}


def test_authz_endpoints_present_in_openapi_with_v1_parity() -> None:
    schema = app.openapi()
    paths = schema["paths"]

    for base_path, expected_methods in AUTHZ_CONTRACT_ROUTES.items():
        v1_path = f"/api/v1{base_path}"
        assert base_path in paths, f"Missing legacy authz contract route: {base_path}"
        assert v1_path in paths, f"Missing /api/v1 parity route: {v1_path}"

        legacy_ops = {m.upper(): spec for m, spec in paths[base_path].items() if m.lower() in HTTP_METHODS}
        v1_ops = {m.upper(): spec for m, spec in paths[v1_path].items() if m.lower() in HTTP_METHODS}
        assert set(legacy_ops.keys()) == expected_methods
        assert set(v1_ops.keys()) == expected_methods

        for method in expected_methods:
            legacy_res = legacy_ops[method].get("responses", {})
            v1_res = v1_ops[method].get("responses", {})
            assert set(legacy_res.keys()) == set(v1_res.keys()), (
                f"Response code mismatch between {base_path} and {v1_path} on {method}"
            )
            legacy_params = {p["name"] for p in legacy_ops[method].get("parameters", [])}
            v1_params = {p["name"] for p in v1_ops[method].get("parameters", [])}
            assert legacy_params == v1_params


def test_domain_routers_maintain_full_api_v1_path_and_method_parity() -> None:
    paths = app.openapi()["paths"]
    non_versioned_prefixes = ("/", "/health", "/uploads")

    for path, path_item in paths.items():
        if path.startswith("/api/v1/") or path in non_versioned_prefixes or path.startswith("/health/") or path.startswith("/uploads/"):
            continue
        v1_path = f"/api/v1{path}"
        assert v1_path in paths, f"Legacy route '{path}' is missing '/api/v1' mount parity"
        legacy_methods = {m.lower() for m in path_item.keys() if m.lower() in HTTP_METHODS}
        v1_methods = {m.lower() for m in paths[v1_path].keys() if m.lower() in HTTP_METHODS}
        assert legacy_methods.issubset(v1_methods), (
            f"Legacy HTTP methods {legacy_methods} not preserved on {v1_path}: {v1_methods}"
        )


def test_authz_response_schemas_exclude_credential_or_secret_fields() -> None:
    schemas = app.openapi().get("components", {}).get("schemas", {})
    forbidden_props = {
        "password",
        "password_hash",
        "otp_hash",
        "refresh_token",
        "reset_token",
        "totp_secret",
        "recovery_codes",
        "secret_key",
        "otp_pepper",
    }
    checked = 0
    for name, definition in schemas.items():
        if any(tok in name for tok in ("Permission", "Authz", "Grant", "RoleCatalog")):
            checked += 1
            props = set(definition.get("properties", {}).keys())
            leaked = props & forbidden_props
            assert not leaked, f"Sensitive fields {leaked} exposed in schema '{name}'"
    assert checked >= 1


def test_live_authz_contract_payload_shapes_on_legacy_and_v1(monkeypatch) -> None:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task029-contract-secret-key-at-least-64-characters-long-here-ok",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)

    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Super",
            "last_name": "Contract",
            "email": "super-contract@iws.lk",
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    token = AccessTokenService(cfg.auth).create_access_token(str(uid), "super-contract@iws.lk", "ADMIN")
    headers = {"Authorization": f"Bearer {token}"}

    test_app = create_app(custom_settings=cfg, init_db_on_startup=False)
    test_app.dependency_overrides[get_db] = lambda: db
    client = TestClient(test_app)

    for prefix in ("", "/api/v1"):
        me_res = client.get(f"{prefix}/auth/me/permissions", headers=headers)
        assert me_res.status_code == 200
        me_body = me_res.json()
        assert {
            "user_id",
            "roles",
            "permissions",
            "is_admin",
            "catalog_version",
            "policy_version",
            "scoped_grants",
        }.issubset(me_body.keys())
        assert "SUPER_ADMIN" in me_body["roles"]

        cat_res = client.get(f"{prefix}/admin/authz/catalog", headers=headers)
        assert cat_res.status_code == 200
        cat_body = cat_res.json()
        assert {"catalog_version", "policy_version", "roles", "permissions"}.issubset(cat_body.keys())

        grants_res = client.get(f"{prefix}/admin/authz/grants", headers=headers)
        assert grants_res.status_code == 200
        assert {"items", "total", "policy_version"}.issubset(grants_res.json().keys())

        user_res = client.get(f"{prefix}/admin/authz/users/{uid}", headers=headers)
        assert user_res.status_code == 200
        assert {
            "user_id",
            "effective_roles",
            "effective_permissions",
            "is_admin",
            "policy_version",
            "grants",
        }.issubset(user_res.json().keys())

        audit_res = client.get(f"{prefix}/admin/authz/audit", headers=headers)
        assert audit_res.status_code == 200
        assert {"items", "total", "limit", "offset"}.issubset(audit_res.json().keys())
