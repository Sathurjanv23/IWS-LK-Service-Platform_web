"""Regression tests for enterprise secret-scanning configuration and synthetic fixtures."""

import importlib.util
import json
import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
GITLEAKS_CONFIG = REPO_ROOT / ".gitleaks.toml"
SCAN_SCRIPT = REPO_ROOT / "scripts" / "run-secret-scan.py"


def _load_scanner_module():
    spec = importlib.util.spec_from_file_location("iws_secret_scan", SCAN_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gitleaks_config_exists_and_does_not_broadly_exclude_docs_or_tests():
    assert GITLEAKS_CONFIG.exists(), ".gitleaks.toml must be present at repository root"
    content = GITLEAKS_CONFIG.read_text(encoding="utf-8")
    assert "useDefault = true" in content
    assert "'''^docs/" not in content
    assert "'''^tests/" not in content


def test_secret_scanner_detects_synthetic_credentials_with_redaction(tmp_path):
    mod = _load_scanner_module()
    synthetic_google = "GOCSPX" + "-UnitTestFixture1234567890ABCD"
    synthetic_aws = "AKIA" + "IOSFODNN7EXAMPLE"

    leaky = tmp_path / "fixture.env"
    leaky.write_text(f"CLIENT_SECRET={synthetic_google}\nAWS={synthetic_aws}\n", encoding="utf-8")

    findings = mod.scan_directory(tmp_path)
    assert len(findings) == 2
    serialized = json.dumps(findings)
    assert synthetic_google not in serialized
    assert synthetic_aws not in serialized
    assert "***REDACTED***" in serialized


def test_secret_scanner_allows_safe_ci_placeholders_and_clean_repo(tmp_path):
    mod = _load_scanner_module()
    safe = tmp_path / "safe.env"
    safe.write_text(
        "SECRET_KEY=test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes\n"
        "GOOGLE_CLIENT_SECRET=test-google-client-secret-placeholder\n",
        encoding="utf-8",
    )
    assert mod.scan_directory(tmp_path) == []
    assert mod.scan_directory(REPO_ROOT / "backend" / "app") == []
