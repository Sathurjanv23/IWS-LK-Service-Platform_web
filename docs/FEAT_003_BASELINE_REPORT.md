# FEAT-003 Baseline Preflight Report

**Verified Starting `origin/main` SHA:** `01f7558d247e22ee8df237ec191a092d29867efe`  
**PR `#34` (`FEAT-002`):** `MERGED` (`2026-12-08T18:26:18Z`) | **Latest `main` CI (`48130304144`):** `success` (58s) | **Open PRs:** `0`

## Verified Baseline Results
- **Backend Pytest:** **89 passed, 0 failed, 0 skipped** (`15` deprecation warnings, `17.25s`).
- **Frontend Tests:** **2 passed, 0 failed** (`httpClient.test.mjs`).
- **Frontend ESLint:** **0 errors, 18 warnings**.
- **Frontend Build:** **PASSED** (`vite build`, `1760` modules, `1.84s`).
- **npm Audit (`--omit=dev`):** **0 production vulnerabilities** (`total: 0`).
- **npm Audit (Full incl. devDependencies):** **11 vulnerabilities** (`1 critical, 8 high, 1 moderate, 1 low`).

## Verified Gaps Addressed in FEAT-003
1. Split runtime vs dev Python dependencies (`requirements.txt` vs `requirements-dev.txt`) + deterministic MongoDB test isolation (`conftest.py`).
2. Remediate remaining `11` frontend devDependency advisories (`SEC-006`) and audit Python packages via `pip-audit`.
3. Eliminate `18` frontend ESLint warnings & `15` backend deprecation warnings; enforce Ruff/mypy + pytest coverage + Playwright E2E.
4. Upgrade basic `git grep` secret check to Gitleaks, add Bandit SAST, Trivy container scan, CycloneDX/SPDX SBOM, ZAP baseline DAST, Dependabot, `CODEOWNERS`, and release/rollback runbooks.
5. `SEC-001` Google OAuth secret rotation remains pending owner action; production deployment remains **BLOCKED**.
