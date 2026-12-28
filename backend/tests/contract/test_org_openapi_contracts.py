"""OpenAPI contract & /api/v1 parity tests for FEAT-006 organization & tenant oversight endpoints."""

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

ORG_CONTRACT_ROUTES: dict[str, set[str]] = {
    "/organizations": {"POST", "GET"},
    "/organizations/switch": {"POST"},
    "/organizations/invitations/mine": {"GET"},
    "/organizations/invitations/accept": {"POST"},
    "/organizations/invitations/reject": {"POST"},
    "/organizations/{org_id}": {"GET", "PATCH"},
    "/organizations/{org_id}/settings": {"GET", "PUT"},
    "/organizations/{org_id}/export-summary": {"POST"},
    "/organizations/{org_id}/suspend": {"POST"},
    "/organizations/{org_id}/reactivate": {"POST"},
    "/organizations/{org_id}/archive": {"POST"},
    "/organizations/{org_id}/deletion-request": {"POST"},
    "/organizations/{org_id}/entitlements": {"GET"},
    "/organizations/{org_id}/audit-logs": {"GET"},
    "/organizations/{org_id}/members": {"GET"},
    "/organizations/{org_id}/members/{member_id}/role": {"PATCH"},
    "/organizations/{org_id}/transfer-ownership": {"POST"},
    "/organizations/{org_id}/members/{member_id}": {"DELETE"},
    "/organizations/{org_id}/leave": {"POST"},
    "/organizations/{org_id}/invitations": {"POST", "GET"},
    "/organizations/{org_id}/invitations/{invite_id}/resend": {"POST"},
    "/organizations/{org_id}/invitations/{invite_id}/revoke": {"POST"},
    "/admin/organizations": {"GET"},
    "/admin/organizations/{org_id}": {"GET"},
    "/admin/organizations/{org_id}/suspend": {"POST"},
    "/admin/organizations/{org_id}/reactivate": {"POST"},
}


def test_organization_endpoints_present_in_openapi_with_v1_parity() -> None:
    schema = app.openapi()
    paths = schema["paths"]

    for base_path, expected_methods in ORG_CONTRACT_ROUTES.items():
        v1_path = f"/api/v1{base_path}"
        assert base_path in paths, f"Missing legacy organization route: {base_path}"
        assert v1_path in paths, f"Missing /api/v1 parity route: {v1_path}"

        legacy_ops = {
            m.upper(): spec for m, spec in paths[base_path].items() if m.lower() in HTTP_METHODS
        }
        v1_ops = {
            m.upper(): spec for m, spec in paths[v1_path].items() if m.lower() in HTTP_METHODS
        }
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


def test_organization_response_schemas_exclude_secret_and_token_hash_fields() -> None:
    schemas = app.openapi().get("components", {}).get("schemas", {})
    forbidden_props = {
        "token_hash",
        "raw_token",
        "invite_pepper",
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
    target_tokens = (
        "Organization",
        "Workspace",
        "TenantEntitlement",
        "SeatUsage",
        "UsageMeter",
        "AdminOrganization",
    )
    checked = 0
    for name, definition in schemas.items():
        if any(tok in name for tok in target_tokens):
            checked += 1
            props = set(definition.get("properties", {}).keys())
            leaked = props & forbidden_props
            assert not leaked, f"Sensitive fields {leaked} exposed in schema '{name}'"
    assert checked >= 10


def test_live_organization_and_diagnostics_contract_shapes(monkeypatch) -> None:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task036-org-contract-secret-key-at-least-64-characters-long-here",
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
            "first_name": "Tenant",
            "last_name": "Contract",
            "email": "tenant-contract@iws.lk",
            "role": "ADMIN",
            "admin_role": "SUPER_ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    token = AccessTokenService(cfg.auth).create_access_token(
        str(uid), "tenant-contract@iws.lk", "ADMIN"
    )
    headers = {"Authorization": f"Bearer {token}"}

    test_app = create_app(custom_settings=cfg, init_db_on_startup=False)
    test_app.dependency_overrides[get_db] = lambda: db
    client = TestClient(test_app)

    for prefix in ("", "/api/v1"):
        orgs_res = client.get(f"{prefix}/organizations", headers=headers)
        assert orgs_res.status_code == 200
        assert {"items", "meta"}.issubset(orgs_res.json().keys())

        switch_res = client.post(
            f"{prefix}/organizations/switch",
            headers=headers,
            json={"organization_id": None},
        )
        assert switch_res.status_code == 200
        assert {
            "mode",
            "organization",
            "membership",
            "organization_id",
            "verified_by_server",
            "source",
            "effective_permissions",
        }.issubset(switch_res.json().keys())

        admin_orgs = client.get(f"{prefix}/admin/organizations", headers=headers)
        assert admin_orgs.status_code == 200
        assert {"items", "meta", "status_counts", "lifecycle_metrics"}.issubset(
            admin_orgs.json().keys()
        )

    diag_res = client.get("/health/diagnostics", headers=headers)
    assert diag_res.status_code == 200
    diag_body = diag_res.json()
    assert {"status", "database_reachable", "config", "multi_tenant"}.issubset(diag_body.keys())
    assert {
        "available",
        "total_organizations",
        "active_organizations",
        "active_memberships",
        "orphan_summary",
    }.issubset(diag_body["multi_tenant"].keys())
