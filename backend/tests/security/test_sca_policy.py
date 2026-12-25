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


def test_sca_passes_only_for_unexpired_exception_fixture(tmp_path):
    mod = _load_sca_module()
    fixture_reg = tmp_path / "active_exceptions.json"
    fixture_reg.write_text(
        json.dumps(
            {
                "policy": {"block_npm_severities": ["critical", "high"]},
                "exceptions": [
                    {
                        "id": "PYSEC-2099-0001",
                        "ecosystem": "pypi",
                        "package": "example-pkg",
                        "version": "1.0.0",
                        "expires_on": "2099-12-31",
                        "owner": "Security Lead",
                        "approval_status": "PENDING_OWNER_APPROVAL",
                        "approved_on": None,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    pip_data = {
        "dependencies": [
            {"name": "example-pkg", "version": "1.0.0", "vulns": [{"id": "PYSEC-2099-0001", "fix_versions": []}]},
        ]
    }
    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy(pip_data, clean_npm, clean_npm, fixture_reg)
    assert result["status"] == "PASS"
    assert len(result["approved_exceptions_applied"]) == 1
    assert result["approved_exceptions_applied"][0]["approval_status"] == "PENDING_OWNER_APPROVAL"


def test_repository_security_exceptions_clear_of_eliminated_jwt_packages():
    mod = _load_sca_module()
    reg_data = json.loads(EXCEPTIONS_FILE.read_text(encoding="utf-8"))
    packages = {entry.get("package") for entry in reg_data.get("exceptions", [])}
    assert "python-jose" not in packages
    assert "ecdsa" not in packages

    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy({"dependencies": []}, clean_npm, clean_npm, EXCEPTIONS_FILE)
    assert result["status"] == "PASS"
    assert result["approved_exceptions_applied"] == []


def test_repository_pillow_exception_is_time_bound_and_pending_owner_approval():
    mod = _load_sca_module()
    reg_data = json.loads(EXCEPTIONS_FILE.read_text(encoding="utf-8"))
    pillow_entries = [
        entry
        for entry in reg_data.get("exceptions", [])
        if entry.get("package") == "pillow" and entry.get("id") == "CVE-2026-137940"
    ]
    assert len(pillow_entries) == 1
    entry = pillow_entries[0]
    assert entry["approval_status"] == "PENDING_OWNER_APPROVAL"
    assert entry["approved_on"] is None
    assert entry["expires_on"] == "2027-03-31"

    pip_data = {
        "dependencies": [
            {"name": "pillow", "version": "13.0.0", "vulns": [{"id": "CVE-2026-137940", "fix_versions": []}]},
        ]
    }
    clean_npm = {"vulnerabilities": {}, "metadata": {"vulnerabilities": {"total": 0}}}
    result = mod.evaluate_sca_policy(pip_data, clean_npm, clean_npm, EXCEPTIONS_FILE)
    assert result["status"] == "PASS"
    assert len(result["approved_exceptions_applied"]) == 1
    assert result["approved_exceptions_applied"][0]["approval_status"] == "PENDING_OWNER_APPROVAL"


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
