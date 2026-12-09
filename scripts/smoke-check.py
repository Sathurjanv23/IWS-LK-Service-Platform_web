"""Environment-agnostic smoke verification script for staging/release readiness checks."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def _fetch(url: str, timeout: float = 5.0) -> tuple[int, str]:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - controlled CLI smoke URL
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def verify_endpoints(backend_url: str, frontend_url: str) -> list[dict[str, object]]:
    """Run baseline liveness, readiness, auth guard, OpenAPI, and UI smoke checks."""
    backend = backend_url.rstrip("/")
    frontend = frontend_url.rstrip("/")
    checks = []

    live_code, _ = _fetch(f"{backend}/health/live")
    checks.append({"check": "backend_health_live", "expected": 200, "actual": live_code, "ok": live_code == 200})

    ready_code, _ = _fetch(f"{backend}/health/ready")
    checks.append({"check": "backend_health_ready", "expected": 200, "actual": ready_code, "ok": ready_code == 200})

    openapi_code, openapi_body = _fetch(f"{backend}/openapi.json")
    openapi_ok = openapi_code == 200 and '"paths"' in openapi_body
    checks.append({"check": "backend_openapi", "expected": 200, "actual": openapi_code, "ok": openapi_ok})

    auth_code, _ = _fetch(f"{backend}/user/profile")
    checks.append({"check": "backend_unauth_rejected", "expected": 401, "actual": auth_code, "ok": auth_code == 401})

    ui_code, ui_body = _fetch(f"{frontend}/")
    ui_ok = ui_code == 200 and "<html" in ui_body.lower()
    checks.append({"check": "frontend_index_html", "expected": 200, "actual": ui_code, "ok": ui_ok})

    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="IWS.LK deployment smoke verifier")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--frontend-url", default="http://127.0.0.1:5173")
    args = parser.parse_args()

    results = verify_endpoints(args.backend_url, args.frontend_url)
    print(json.dumps({"results": results}, indent=2))
    return 0 if all(item["ok"] for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
