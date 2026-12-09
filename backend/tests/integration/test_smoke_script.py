"""Tests for deployment smoke-check verifier script."""

import importlib.util
import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
SMOKE_SCRIPT = REPO_ROOT / "scripts" / "smoke-check.py"


def _load_smoke_module():
    spec = importlib.util.spec_from_file_location("iws_smoke_check", SMOKE_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_verify_endpoints_evaluates_health_openapi_auth_and_ui(monkeypatch):
    mod = _load_smoke_module()
    responses = {
        "http://backend.local/health/live": (200, '{"status":"ok"}'),
        "http://backend.local/health/ready": (200, '{"status":"ready"}'),
        "http://backend.local/openapi.json": (200, '{"openapi":"3.1.0","paths":{}}'),
        "http://backend.local/user/profile": (401, '{"detail":"Not authenticated"}'),
        "http://frontend.local/": (200, "<!doctype html><html></html>"),
    }
    monkeypatch.setattr(mod, "_fetch", lambda url, timeout=5.0: responses[url])

    results = mod.verify_endpoints("http://backend.local", "http://frontend.local")
    assert len(results) == 5
    assert all(r["ok"] for r in results)

    # Simulate database readiness failure
    responses["http://backend.local/health/ready"] = (503, '{"status":"unavailable"}')
    degraded = mod.verify_endpoints("http://backend.local", "http://frontend.local")
    ready_entry = next(r for r in degraded if r["check"] == "backend_health_ready")
    assert ready_entry["ok"] is False
