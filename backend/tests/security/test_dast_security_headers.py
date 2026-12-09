"""DAST-supporting security tests: OWASP ZAP evaluator, Nginx headers, and error disclosure checks."""

import importlib.util
import json
import pathlib

from fastapi.testclient import TestClient
from main import app

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
EVALUATOR_SCRIPT = REPO_ROOT / "scripts" / "evaluate-zap-report.py"


def _load_zap_evaluator():
    spec = importlib.util.spec_from_file_location("iws_zap_eval", EVALUATOR_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_zap_evaluator_blocks_high_risk_alerts_only(tmp_path):
    mod = _load_zap_evaluator()
    medium_only = tmp_path / "medium.json"
    medium_only.write_text(
        json.dumps({"site": [{"alerts": [{"pluginid": "10038", "name": "CSP Missing", "riskcode": "2", "riskdesc": "Medium (Warning)"}]}]}),
        encoding="utf-8",
    )
    ok = mod.evaluate_zap_reports([medium_only])
    assert ok["status"] == "PASS"
    assert ok["counts"]["Medium"] == 1

    high_alert = tmp_path / "high.json"
    high_alert.write_text(
        json.dumps({"site": [{"alerts": [{"pluginid": "40012", "name": "Reflected XSS", "riskcode": "3", "riskdesc": "High (High)"}]}]}),
        encoding="utf-8",
    )
    fail = mod.evaluate_zap_reports([high_alert])
    assert fail["status"] == "FAIL"
    assert fail["counts"]["High"] == 1


def test_nginx_and_backend_security_baseline_headers():
    nginx_conf = (REPO_ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    assert "server_tokens off" in nginx_conf
    assert "X-Content-Type-Options" in nginx_conf
    assert "X-Frame-Options" in nginx_conf
    assert "Referrer-Policy" in nginx_conf
    assert "Permissions-Policy" in nginx_conf
    assert "Content-Security-Policy" in nginx_conf
    assert "frame-ancestors 'self'" in nginx_conf
    assert "object-src 'none'" in nginx_conf

    client = TestClient(app)
    res = client.get("/health/live")
    assert res.status_code == 200
    assert "traceback" not in res.text.lower()
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "permissions-policy" in res.headers
    api_csp = res.headers.get("content-security-policy", "")
    assert "default-src 'none'" in api_csp
    assert "frame-ancestors 'none'" in api_csp

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert docs_res.headers.get("x-frame-options") == "DENY"
    docs_csp = docs_res.headers.get("content-security-policy", "")
    assert "frame-ancestors 'none'" in docs_csp
    assert "object-src 'none'" in docs_csp
    assert "'unsafe-inline'" not in docs_csp
