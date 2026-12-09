"""Governance test validating Dependabot coverage across all repository ecosystems."""

import pathlib

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_dependabot_covers_all_required_ecosystems():
    cfg_path = REPO_ROOT / ".github" / "dependabot.yml"
    assert cfg_path.exists(), ".github/dependabot.yml is required"
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert data["version"] == 2
    updates = data["updates"]

    ecosystems = set()
    for item in updates:
        eco = item["package-ecosystem"]
        dirs = item.get("directories") or [item.get("directory")]
        for d in dirs:
            ecosystems.add((eco, d))

    expected = {
        ("pip", "/backend"),
        ("npm", "/frontend"),
        ("npm", "/e2e"),
        ("github-actions", "/"),
        ("docker", "/backend"),
        ("docker", "/frontend"),
    }
    assert expected <= ecosystems, f"Missing Dependabot ecosystems: {expected - ecosystems}"
