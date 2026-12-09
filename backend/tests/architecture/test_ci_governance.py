"""CI/CD governance tests validating permissions, concurrency, timeouts, and modular workflows."""

import pathlib

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_modular_workflows_enforce_least_privilege_concurrency_and_timeouts():
    wf_dir = REPO_ROOT / ".github" / "workflows"
    expected_workflows = {"ci.yml", "security.yml", "container.yml"}
    actual = {p.name for p in wf_dir.glob("*.yml")}
    assert expected_workflows <= actual, f"Missing modular workflows: {expected_workflows - actual}"

    for wf_path in sorted(wf_dir.glob("*.yml")):
        data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        assert "permissions" in data, f"{wf_path.name} missing explicit permissions block"
        assert "concurrency" in data, f"{wf_path.name} missing concurrency cancellation control"
        for job_id, job in data.get("jobs", {}).items():
            assert "timeout-minutes" in job, f"{wf_path.name}:{job_id} missing timeout-minutes"


def test_trivy_and_zap_still_enforced_in_container_workflow():
    container_wf = (REPO_ROOT / ".github" / "workflows" / "container.yml").read_text(encoding="utf-8")
    assert "trivy config ." in container_wf
    assert "trivy image " in container_wf
    assert "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6" in container_wf
