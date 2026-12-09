"""Container security and Docker Compose configuration hardening checks."""

import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_dockerfiles_enforce_non_root_pinned_bases_and_healthchecks():
    backend_df = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")

    for df_name, content in (("backend/Dockerfile", backend_df), ("frontend/Dockerfile", frontend_df)):
        from_lines = [line.strip() for line in content.splitlines() if line.strip().startswith("FROM ")]
        assert from_lines, f"{df_name} missing FROM instruction"
        for fl in from_lines:
            assert ":latest" not in fl.lower(), f"{df_name} must pin image version tags cleanly: {fl}"
        assert "HEALTHCHECK " in content, f"{df_name} must declare a HEALTHCHECK instruction"

    assert "USER appuser" in backend_df, "backend/Dockerfile must drop root privileges with USER appuser"
    assert "pip uninstall -y setuptools pip" in backend_df, (
        "backend/Dockerfile must strip build-time pip/setuptools packages from runtime layers"
    )
    assert "nginx-unprivileged" in frontend_df, "frontend/Dockerfile must use unprivileged nginx runtime"


def test_docker_compose_isolates_internal_database_network():
    compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "internal: true" in compose
    assert "service_healthy" in compose
    assert "/health/ready" in compose


def test_ci_enforces_trivy_container_and_iac_scanning():
    wf = (REPO_ROOT / ".github" / "workflows" / "container.yml").read_text(encoding="utf-8")
    assert "trivy config ." in wf
    assert "trivy image " in wf
    assert "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6" in wf
