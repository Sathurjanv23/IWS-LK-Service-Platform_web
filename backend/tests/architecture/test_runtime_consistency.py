"""Cross-platform runtime consistency tests across local config, Docker, CI, and ML policy."""

import pathlib

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_python_runtime_aligned_across_local_docker_and_ci():
    py_ver = (REPO_ROOT / ".python-version").read_text(encoding="utf-8").strip()
    assert py_ver == "3.12"

    backend_df = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert f"FROM python:{py_ver}-slim" in backend_df

    for wf_name in ("ci.yml", "security.yml", "deploy-staging.yml", "release.yml"):
        wf_data = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / wf_name).read_text(encoding="utf-8"))
        for job in wf_data.get("jobs", {}).values():
            for step in job.get("steps", []):
                with_cfg = step.get("with", {})
                if "python-version" in with_cfg:
                    assert str(with_cfg["python-version"]) == py_ver, f"{wf_name} python-version drift"


def test_node_runtime_aligned_across_local_docker_and_ci():
    node_ver = (REPO_ROOT / ".nvmrc").read_text(encoding="utf-8").strip()
    assert node_ver == "20"

    frontend_df = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    assert f"FROM node:{node_ver}-alpine" in frontend_df

    for wf_name in ("ci.yml", "security.yml", "release.yml"):
        wf_data = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / wf_name).read_text(encoding="utf-8"))
        for job in wf_data.get("jobs", {}).values():
            for step in job.get("steps", []):
                with_cfg = step.get("with", {})
                if "node-version" in with_cfg:
                    assert str(with_cfg["node-version"]) == node_ver, f"{wf_name} node-version drift"


def test_ml_artifacts_compatible_versions_pinned_and_documented():
    req_txt = (REPO_ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert "scikit-learn==1.6.1" in req_txt
    assert "numpy==1.26.4" in req_txt

    ml_doc = (REPO_ROOT / "docs" / "AI_ML_AUDIT.md").read_text(encoding="utf-8")
    assert "0.2342" in ml_doc
