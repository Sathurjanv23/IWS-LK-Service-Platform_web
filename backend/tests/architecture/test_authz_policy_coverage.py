"""Architecture & AST gates enforcing zero unguarded endpoints and zero legacy role checks (Task 029)."""

from __future__ import annotations

import ast
import pathlib

import main as main_module
from app.modules.authorization import ROLE_CATALOG, Permission, RoleId
from fastapi.routing import APIRoute

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN_DIRS = (
    BACKEND_ROOT / "app" / "routes",
    BACKEND_ROOT / "app" / "api",
    BACKEND_ROOT / "app" / "bootstrap",
    BACKEND_ROOT / "app" / "modules",
)
POLICY_DEPENDENCY_MARKERS = (
    "require_permission",
    "require_any_permission",
    "get_policy_principal",
    "_upload_policy_principal",
)

# Exact documented endpoints that intentionally do NOT use a policy dependency:
# - Public / self-authenticated identity, MFA, and passkey flows
# - Health probes (/health/diagnostics enforces SYSTEM_DIAGNOSTIC_READ inline to prevent import cycles)
# - Unauthenticated stateless AI estimation helpers
# - Public user review summary and public v1 task discovery list
_SHARED_PUBLIC_OR_SELF_AUTH_BASE_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("POST", "/auth/register"),
        ("POST", "/auth/verify-otp"),
        ("POST", "/auth/resend-otp"),
        ("POST", "/auth/login"),
        ("POST", "/auth/refresh"),
        ("POST", "/auth/logout"),
        ("POST", "/auth/logout-all"),
        ("GET", "/auth/sessions"),
        ("DELETE", "/auth/sessions/{session_id}"),
        ("GET", "/auth/security-activity"),
        ("GET", "/auth/me"),
        ("POST", "/auth/send-magic-link"),
        ("POST", "/auth/verify-magic-link"),
        ("POST", "/auth/forgot-password"),
        ("POST", "/auth/reset-password"),
        ("PUT", "/auth/change-password"),
        ("POST", "/auth/change-password"),
        ("POST", "/auth/request-email-change"),
        ("POST", "/auth/confirm-email-change"),
        ("POST", "/auth/admin/login"),
        ("POST", "/auth/admin/accept-invite"),
        ("GET", "/auth/google/url"),
        ("GET", "/auth/google/login"),
        ("GET", "/auth/google/callback"),
        ("POST", "/auth/oauth/exchange"),
        ("GET", "/auth/oauth/links"),
        ("POST", "/auth/oauth/google/link-url"),
        ("DELETE", "/auth/oauth/links/google"),
        ("GET", "/auth/mfa/status"),
        ("POST", "/auth/mfa/totp/setup"),
        ("POST", "/auth/mfa/totp/enable"),
        ("POST", "/auth/mfa/disable"),
        ("POST", "/auth/mfa/recovery-codes/regenerate"),
        ("POST", "/auth/mfa/verify"),
        ("GET", "/auth/passkeys"),
        ("POST", "/auth/passkeys/register/options"),
        ("POST", "/auth/passkeys/register/verify"),
        ("DELETE", "/auth/passkeys/{credential_id}"),
        ("PATCH", "/auth/passkeys/{credential_id}"),
        ("POST", "/auth/passkeys/login/options"),
        ("POST", "/auth/passkeys/login/verify"),
        ("POST", "/ai/task-understanding"),
        ("POST", "/ai/price-estimate"),
        ("POST", "/ai/sentiment-analysis"),
        ("GET", "/ai/demand-forecast"),
        ("GET", "/reviews/user/{user_id}"),
    }
)

DOCUMENTED_NON_POLICY_ROUTES: frozenset[tuple[str, str]] = (
    _SHARED_PUBLIC_OR_SELF_AUTH_BASE_ROUTES
    | frozenset((method, f"/api/v1{path}") for method, path in _SHARED_PUBLIC_OR_SELF_AUTH_BASE_ROUTES)
    | frozenset(
        {
            ("GET", "/"),
            ("GET", "/health"),
            ("GET", "/health/live"),
            ("GET", "/health/startup"),
            ("GET", "/health/ready"),
            ("GET", "/health/diagnostics"),
            ("GET", "/api/v1/tasks/available"),
        }
    )
)


def _walk_api_routes(routes, ancestor_prefix: str = ""):
    """Recursively enumerate every FastAPI APIRoute with its exact OpenAPI path."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield f"{ancestor_prefix}{route.path}", sorted(route.methods), route
        elif hasattr(route, "original_router"):
            router_prefix = getattr(route.original_router, "prefix", "") or ""
            for sub_route in route.original_router.routes:
                if isinstance(sub_route, APIRoute):
                    yield f"{ancestor_prefix}{sub_route.path}", sorted(sub_route.methods), sub_route
                else:
                    yield from _walk_api_routes([sub_route], f"{ancestor_prefix}{router_prefix}")


def _collect_dependency_names(dependant) -> list[str]:
    names: list[str] = []
    for dep in dependant.dependencies:
        call = dep.call
        names.append(getattr(call, "__qualname__", getattr(call, "__name__", str(call))))
        names.extend(_collect_dependency_names(dep))
    return names


def test_zero_legacy_require_roles_calls_in_application_code() -> None:
    """Ensure all migrated routes and services have zero calls to deprecated require_roles."""
    violations: list[str] = []
    targets = [BACKEND_ROOT / "main.py"]
    for scan_dir in SCAN_DIRS:
        targets.extend(sorted(scan_dir.rglob("*.py")))

    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
                if name == "require_roles":
                    rel = path.relative_to(BACKEND_ROOT)
                    violations.append(f"{rel}:{node.lineno}")

    assert not violations, f"Deprecated require_roles(...) calls found: {violations}"


def test_all_non_allowlisted_api_routes_enforce_central_authorization_policy() -> None:
    """Fail if any new/existing protected route lacks explicit policy dependencies or drifts from allowlist."""
    walked = list(_walk_api_routes(main_module.app.routes))
    openapi_paths = set(main_module.app.openapi()["paths"].keys())
    walked_paths = {path for path, _, _ in walked}
    assert walked_paths == openapi_paths, (
        f"Route walker drifted from FastAPI OpenAPI schema: "
        f"extra={sorted(walked_paths - openapi_paths)}, missing={sorted(openapi_paths - walked_paths)}"
    )

    observed_pairs: set[tuple[str, str]] = set()
    unguarded_routes: list[str] = []

    for path, methods, route in walked:
        dep_names = _collect_dependency_names(route.dependant)
        has_policy = any(any(marker in name for marker in POLICY_DEPENDENCY_MARKERS) for name in dep_names)
        for method in methods:
            pair = (method, path)
            observed_pairs.add(pair)
            if not has_policy and pair not in DOCUMENTED_NON_POLICY_ROUTES:
                unguarded_routes.append(f"{method} {path} (deps={dep_names})")
            # Admin routes must NEVER rely on allowlist exemptions
            if (path.startswith("/admin") or path.startswith("/api/v1/admin")) and not has_policy:
                unguarded_routes.append(f"ADMIN_EXEMPTION_FORBIDDEN: {method} {path}")

    assert not unguarded_routes, "Routes missing centralized policy dependency:\n" + "\n".join(unguarded_routes)

    stale_allowlist = sorted(DOCUMENTED_NON_POLICY_ROUTES - observed_pairs)
    assert not stale_allowlist, f"Stale entries in DOCUMENTED_NON_POLICY_ROUTES allowlist: {stale_allowlist}"


def test_role_catalog_and_permission_enums_are_complete_and_consistent() -> None:
    """Verify ROLE_CATALOG covers every RoleId and references valid Permission enums."""
    assert set(ROLE_CATALOG.keys()) == set(RoleId), "ROLE_CATALOG keys must match RoleId enum members"
    for role_id, definition in ROLE_CATALOG.items():
        assert isinstance(definition.permissions, frozenset)
        for perm in definition.permissions:
            assert isinstance(perm, Permission), f"Invalid permission {perm!r} in role {role_id}"
