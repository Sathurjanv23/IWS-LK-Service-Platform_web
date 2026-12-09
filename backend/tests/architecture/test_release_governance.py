"""Tests enforcing manual controlled release workflow and SEC-001 production gate."""

import pathlib

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_release_workflow_is_manual_and_enforces_sec_001_gate():
    wf_path = REPO_ROOT / ".github" / "workflows" / "release.yml"
    assert wf_path.exists()
    text = wf_path.read_text(encoding="utf-8")
    data = yaml.safe_load(text)

    # PyYAML parses bare `on:` as boolean True or "on" depending on version
    triggers = data.get("on") if "on" in data else data.get(True)
    assert isinstance(triggers, dict) and "workflow_dispatch" in triggers
    assert "push" not in triggers and "pull_request" not in triggers

    assert "SEC_001_OAUTH_ROTATED" in text
    assert "sha256sum -c release-checksums.txt" in text
