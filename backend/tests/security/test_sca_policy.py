"""Regression tests for SCA dependency security policy and exception governance."""

import importlib.util
import json
import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
SCA_SCRIPT = REPO_ROOT / "scripts" / "run-sca-audit.py"
EXCEPTIONS_FILE = REPO_ROOT / "docs" / "devsecops" / "security-exceptions.json"


def _load_sca_module():
    spec = importlib.util.spec_from_file_location("iws_sca_audit", SCA_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sca_passes_only_for_active_approved_python_jwt_debt():
    mod = _load_sca_module()
    pip_data = {
        "dependencies": [
            {"name": "python-jose", "version": "3.5.0", "vulns": [{"id": "PYSEC-2026-4298", "fix_versions": []}]},
            {"name": "ecdsa", "version": "0.19.2", "vulns": [{"id": "PYSEC-2026-1325", "fix_versions": []}]},
        ]
    }
    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy(pip_data, clean_npm, clean_npm, EXCEPTIONS_FILE)
    assert result["status"] == "PASS"
    assert len(result["approved_exceptions_applied"]) == 2
    assert all(ex["approval_status"] == "PENDING_OWNER_APPROVAL" for ex in result["approved_exceptions_applied"])
    reg_data = json.loads(EXCEPTIONS_FILE.read_text(encoding="utf-8"))
    assert all(entry.get("approved_on") is None for entry in reg_data["exceptions"])


def test_sca_fails_on_unapproved_python_or_npm_dev_critical_vulnerability():
    mod = _load_sca_module()
    pip_data = {
        "dependencies": [
            {"name": "fastapi", "version": "0.100.0", "vulns": [{"id": "CVE-2099-0001", "fix_versions": ["0.166.0"]}]}
        ]
    }
    dev_high_npm = {
        "vulnerabilities": {"vite": {"severity": "high", "isDirect": True}},
        "metadata": {"vulnerabilities": {"high": 1, "total": 1}},
    }
    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy(pip_data, dev_high_npm, clean_npm, EXCEPTIONS_FILE)
    assert result["status"] == "FAIL"
    assert any("fastapi" in v for v in result["violations"])
    assert any("vite" in v and "full" in v for v in result["violations"])


def test_sca_fails_when_security_exception_is_expired(tmp_path):
    mod = _load_sca_module()
    expired_reg = tmp_path / "exceptions.json"
    expired_reg.write_text(
        json.dumps(
            {
                "policy": {"block_npm_severities": ["critical", "high"]},
                "exceptions": [
                    {
                        "id": "PYSEC-2026-4298",
                        "ecosystem": "pypi",
                        "package": "python-jose",
                        "version": "3.5.0",
                        "expires_on": "2020-01-01",
                        "owner": "Security Lead",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    pip_data = {
        "dependencies": [
            {"name": "python-jose", "version": "3.5.0", "vulns": [{"id": "PYSEC-2026-4298", "fix_versions": []}]}
        ]
    }
    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy(pip_data, clean_npm, clean_npm, expired_reg)
    assert result["status"] == "FAIL"
    assert result["summary"]["expired_exceptions"] == 1
