# FEAT-003 CI/CD & Orchestration Report

## Modular Workflows Established
1. `.github/workflows/ci.yml`: `backend-ci` (Ruff, Mypy, Bandit, API Contract tests, Pytest + `--cov=app`), `frontend-ci` (`test:coverage`, ESLint `--max-warnings 0`, `vite build`), `e2e-ci` (Playwright Chromium + `mongo:7` + uvicorn + `vite preview`).
2. `.github/workflows/security.yml`: `secret-scan` (Gitleaks v8.24.2 tree/PR-diff/redacted history + self-test) and `sca-audit` (`pip-audit` + `npm audit` against unexpired `security-exceptions.json`), plus weekly Monday `02:00 UTC` schedule.
3. `.github/workflows/container.yml`: `container-ci` (Docker Compose validation, Docker builds, non-root UID check, Trivy v0.77.0 IaC & image CVEs, CycloneDX/SPDX SBOMs + SHA-256 provenance, Compose stack health, OWASP ZAP baseline DAST).
4. `.github/workflows/deploy-staging.yml`: Manual `workflow_dispatch` staging smoke verifier (`scripts/smoke-check.py`) enforcing `SEC_001_OAUTH_ROTATED` gate for production dry-runs.
5. `.github/workflows/release.yml`: Manual `workflow_dispatch` semver release pipeline producing signed container archives, SCA reports, metadata, and SHA-256 checksum bundles.

## CI Governance Invariants Verified Automatically
- `permissions: contents: read` on all workflows
- `concurrency` cancellation on PR branches
- `timeout-minutes` on every job
- Immutable 40-char commit SHA pinning for all third-party GitHub Actions
