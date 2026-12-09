"""Governance tests validating Dependabot coverage, group boundaries, and compatibility ignores."""

import pathlib

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def _load_dependabot():
    cfg_path = REPO_ROOT / ".github" / "dependabot.yml"
    assert cfg_path.exists(), ".github/dependabot.yml is required"
    return yaml.safe_load(cfg_path.read_text(encoding="utf-8"))


def test_dependabot_covers_all_required_ecosystems():
    data = _load_dependabot()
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


def test_dependabot_protects_ml_runtime_bcrypt_and_keeps_security_updates_enabled():
    data = _load_dependabot()
    by_key = {}
    for item in data["updates"]:
        key = (item["package-ecosystem"], item.get("directory") or tuple(item.get("directories", [])))
        by_key[key] = item
        # Every ignore rule must specify `update-types` starting with `version-update:` so security fixes are never muted.
        for rule in item.get("ignore", []):
            update_types = rule.get("update-types")
            assert update_types, f"Bare ignore on {rule} would suppress security updates"
            assert all(ut.startswith("version-update:") for ut in update_types), (
                f"Ignore update-types must preserve security patches: {rule}"
            )

    pip_cfg = by_key[("pip", "/backend")]
    assert pip_cfg["groups"]["ml-stack"]["update-types"] == ["patch"]
    assert "backend-dev-tooling" in pip_cfg["groups"]
    runtime_excludes = set(pip_cfg["groups"]["backend-runtime"]["exclude-patterns"])
    assert {"scikit-learn", "numpy", "ruff", "mypy", "bandit"} <= runtime_excludes

    pip_ignores = {r["dependency-name"]: set(r["update-types"]) for r in pip_cfg["ignore"]}
    assert "version-update:semver-minor" in pip_ignores["scikit-learn"]
    assert "version-update:semver-major" in pip_ignores["scikit-learn"]
    assert "version-update:semver-minor" in pip_ignores["numpy"]
    assert "version-update:semver-major" in pip_ignores["bcrypt"]

    npm_fe = by_key[("npm", "/frontend")]
    assert "eslint-stack" in npm_fe["groups"]
    assert "eslint" in npm_fe["groups"]["frontend-minor-patch"]["exclude-patterns"]
    fe_ignores = {r["dependency-name"]: set(r["update-types"]) for r in npm_fe["ignore"]}
    assert "version-update:semver-major" in fe_ignores["@babel/*"]
    assert "version-update:semver-major" in fe_ignores["eslint"]

    docker_cfg = by_key[("docker", ("/backend", "/frontend"))]
    docker_ignores = {r["dependency-name"]: set(r["update-types"]) for r in docker_cfg["ignore"]}
    assert {"version-update:semver-minor", "version-update:semver-major"} <= docker_ignores["python"]
    assert {"version-update:semver-minor", "version-update:semver-major"} <= docker_ignores["node"]
