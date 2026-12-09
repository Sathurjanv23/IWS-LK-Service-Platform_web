"""Tests enforcing presence and integrity of repository governance files."""

import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_required_repository_governance_files_present():
    codeowners = REPO_ROOT / ".github" / "CODEOWNERS"
    pr_tpl = REPO_ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md"
    sec_md = REPO_ROOT / "SECURITY.md"
    contrib_md = REPO_ROOT / "CONTRIBUTING.md"

    for f in (codeowners, pr_tpl, sec_md, contrib_md):
        assert f.exists() and f.read_text(encoding="utf-8").strip(), f"Missing or empty governance file: {f}"

    assert "@Sathurjanv23" in codeowners.read_text(encoding="utf-8")
    assert "SEC-001" in sec_md.read_text(encoding="utf-8")
    assert "Gitleaks" in pr_tpl.read_text(encoding="utf-8")
