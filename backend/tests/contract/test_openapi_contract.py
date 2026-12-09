"""Automated OpenAPI contract, backward-compatibility, and response-safety tests."""

import json
import pathlib

from fastapi.testclient import TestClient
from main import app

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
BASELINE_CONTRACT = REPO_ROOT / "docs" / "devsecops" / "openapi-contract.json"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def test_openapi_schema_is_valid_and_preserves_baseline_endpoints():
    assert BASELINE_CONTRACT.exists(), "Baseline OpenAPI contract snapshot is missing"
    baseline = json.loads(BASELINE_CONTRACT.read_text(encoding="utf-8"))

    schema = app.openapi()
    assert str(schema.get("openapi", "")).startswith("3.")
    paths = schema.get("paths", {})
    assert len(paths) >= len(baseline["endpoints"])

    missing: list[str] = []
    for path, expected_methods in baseline["endpoints"].items():
        if path not in paths:
            missing.append(f"MISSING PATH: {path}")
            continue
        actual_methods = {m.upper() for m in paths[path].keys() if m.lower() in HTTP_METHODS}
        for method in expected_methods:
            if method not in actual_methods:
                missing.append(f"MISSING METHOD: {method} {path}")

    assert not missing, "Breaking OpenAPI contract changes detected:\n" + "\n".join(missing)


def test_v1_and_health_contract_routes_present():
    paths = app.openapi()["paths"]
    for required in (
        "/health",
        "/health/live",
        "/health/ready",
        "/auth/login",
        "/api/v1/auth/login",
        "/user/profile",
        "/api/v1/user/profile",
        "/api/v1/tasks",
        "/api/v1/tasks/available",
        "/ai/task-understanding",
        "/ai/price-estimate",
    ):
        assert required in paths, f"Required contract route '{required}' missing from OpenAPI"


def test_public_user_response_schemas_exclude_sensitive_fields():
    schemas = app.openapi().get("components", {}).get("schemas", {})
    sensitive = {"password", "otp_hash", "reset_token", "secret_key", "otp_pepper"}
    for name, definition in schemas.items():
        if "UserResponse" in name:
            props = set(definition.get("properties", {}).keys())
            leaked = props & sensitive
            assert not leaked, f"Sensitive fields {leaked} exposed in response schema '{name}'"


def test_contract_validation_and_auth_error_status_codes():
    client = TestClient(app)
    res_unauth = client.get("/api/v1/user/profile")
    assert res_unauth.status_code == 401
    assert "detail" in res_unauth.json()

    res_bad = client.post("/auth/login", json={"email": "not-an-email"})
    assert res_bad.status_code == 422
    assert "detail" in res_bad.json()
