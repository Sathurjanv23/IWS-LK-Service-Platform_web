# Enterprise CI/CD Architecture

## Modular GitHub Actions Workflows

IWS.LK separates quality, security, container verification, staging validation, and release orchestration across focused workflows under `.github/workflows/`:

| Workflow | File | Triggers | Jobs |
| --- | --- | --- | --- |
| Application CI | `ci.yml` | `push` (`main`, `master`), `pull_request` (`main`, `master`, `feat/**`) | `backend-ci`, `frontend-ci`, `e2e-ci` |
| DevSecOps Security | `security.yml` | `push`, `pull_request`, weekly `schedule` (`0 2 * * 1`), `workflow_dispatch` | `secret-scan`, `sca-audit` |
| Container & DAST | `container.yml` | `push`, `pull_request`, `workflow_dispatch` | `container-ci` |
| Staging Smoke | `deploy-staging.yml` | `workflow_dispatch` only | `staging-smoke` |
| Controlled Release | `release.yml` | `workflow_dispatch` only | `prepare-release` |

## Hardening Controls Applied to All Workflows

1. **Least-Privilege `GITHUB_TOKEN`:** Top-level `permissions: contents: read` on all workflows.
2. **Immutable Action Pinning:** Every `uses:` action is pinned to its verified 40-character Git commit SHA (enforced by `backend/tests/architecture/test_supply_chain_pinning.py`).
3. **Concurrency Cancellation:** PR workflows cancel superseded runs while protecting `main` runs.
4. **Explicit Timeouts:** Every job sets `timeout-minutes` (`10`–`20` min) enforced by `backend/tests/architecture/test_ci_governance.py`.
5. **SHA-256 Verified Security Binaries:** Standalone scanners (`gitleaks v8.24.2`, `trivy v0.77.0`) verify tarball SHA-256 hashes prior to execution.
