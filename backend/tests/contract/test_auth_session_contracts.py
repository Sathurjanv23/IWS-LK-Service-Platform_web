"""Contract tests for /auth/* and /api/v1/auth/* session lifecycle APIs and OpenAPI schemas."""

from fastapi.testclient import TestClient
from main import app


def test_legacy_and_v1_auth_session_parity():
    paths = app.openapi()["paths"]
    expected = {
        "/refresh": {"post"},
        "/logout": {"post"},
        "/logout-all": {"post"},
        "/sessions": {"get"},
        "/sessions/{session_id}": {"delete"},
        "/security-activity": {"get"},
        "/mfa/status": {"get"},
        "/mfa/totp/setup": {"post"},
        "/mfa/totp/enable": {"post"},
        "/mfa/disable": {"post"},
        "/mfa/recovery-codes/regenerate": {"post"},
        "/mfa/verify": {"post"},
        "/passkeys": {"get"},
        "/passkeys/register/options": {"post"},
        "/passkeys/register/verify": {"post"},
        "/passkeys/login/options": {"post"},
        "/passkeys/login/verify": {"post"},
        "/passkeys/{credential_id}": {"patch", "delete"},
        "/change-password": {"post", "put"},
        "/login": {"post"},
        "/admin/login": {"post"},
        "/verify-magic-link": {"post"},
    }
    for suffix, methods in expected.items():
        legacy_path = f"/auth{suffix}"
        v1_path = f"/api/v1/auth{suffix}"
        assert legacy_path in paths, f"Missing legacy route {legacy_path}"
        assert v1_path in paths, f"Missing versioned route {v1_path}"
        for method in methods:
            assert method in paths[legacy_path], f"Missing {method.upper()} on {legacy_path}"
            assert method in paths[v1_path], f"Missing {method.upper()} on {v1_path}"


def test_session_endpoints_declare_explicit_typed_response_schemas():
    schema = app.openapi()
    paths = schema["paths"]
    expected_refs = {
        ("/api/v1/auth/refresh", "post"): "RefreshSessionResponse",
        ("/api/v1/auth/logout", "post"): "LogoutResponse",
        ("/api/v1/auth/logout-all", "post"): "LogoutAllResponse",
        ("/api/v1/auth/sessions", "get"): "ActiveSessionsResponse",
        ("/api/v1/auth/sessions/{session_id}", "delete"): "RevokeSessionResponse",
        ("/api/v1/auth/security-activity", "get"): "SecurityActivityResponse",
        ("/api/v1/auth/mfa/status", "get"): "MfaStatusResponse",
        ("/api/v1/auth/mfa/totp/setup", "post"): "TotpSetupResponse",
        ("/api/v1/auth/mfa/totp/enable", "post"): "MfaEnableResponse",
        ("/api/v1/auth/mfa/disable", "post"): "MfaDisableResponse",
        ("/api/v1/auth/mfa/recovery-codes/regenerate", "post"): "MfaRecoveryCodesResponse",
        ("/api/v1/auth/mfa/verify", "post"): "MfaChallengeVerifyResponse",
        ("/api/v1/auth/passkeys", "get"): "PasskeyListResponse",
        ("/api/v1/auth/passkeys/register/options", "post"): "PasskeyRegisterOptionsResponse",
        ("/api/v1/auth/passkeys/register/verify", "post"): "PasskeyRegisterVerifyResponse",
        ("/api/v1/auth/passkeys/login/options", "post"): "PasskeyLoginOptionsResponse",
        ("/api/v1/auth/passkeys/login/verify", "post"): "PasskeyLoginVerifyResponse",
        ("/api/v1/auth/passkeys/{credential_id}", "patch"): "PasskeyRenameResponse",
        ("/api/v1/auth/passkeys/{credential_id}", "delete"): "PasskeyDeleteResponse",
        ("/api/v1/auth/change-password", "post"): "ChangePasswordResponse",
        ("/api/v1/auth/change-password", "put"): "ChangePasswordResponse",
    }
    for (path, method), schema_name in expected_refs.items():
        op = paths[path][method]
        ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        assert ref.endswith(f"/{schema_name}"), f"Expected {schema_name} on {method} {path}, got {ref}"


def test_all_response_schemas_exclude_credential_and_digest_fields():
    schemas = app.openapi().get("components", {}).get("schemas", {})
    forbidden_fields = {
        "password",
        "password_hash",
        "otp_hash",
        "reset_token",
        "magic_token",
        "secret_key",
        "otp_pepper",
        "refresh_token",
        "refresh_token_digest",
        "previous_refresh_digest",
        "token_family_id",
        "totp_secret",
        "recovery_code_hashes",
    }
    for name, definition in schemas.items():
        if name.endswith("Response"):
            props = set(definition.get("properties", {}).keys())
            leaked = props & forbidden_fields
            assert not leaked, f"Sensitive fields {leaked} exposed in response schema '{name}'"


def test_v1_session_routes_enforce_auth_fail_closed():
    client = TestClient(app)
    assert client.get("/api/v1/auth/sessions").status_code == 401
    assert client.get("/api/v1/auth/security-activity").status_code == 401
    assert client.get("/api/v1/auth/mfa/status").status_code == 401
    assert client.post("/api/v1/auth/mfa/totp/setup").status_code == 401
    assert client.post("/api/v1/auth/logout-all").status_code == 401
    assert client.post("/api/v1/auth/change-password").status_code == 401
    assert client.put("/api/v1/user/change-password").status_code == 401
    assert client.patch("/api/v1/auth/passkeys/nonexistent", json={"device_name": "Updated"}).status_code == 401
    assert client.delete("/api/v1/auth/passkeys/nonexistent").status_code == 401
    assert client.delete("/api/v1/auth/sessions/nonexistent").status_code == 401
