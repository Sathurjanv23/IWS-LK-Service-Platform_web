# 07 | Test coverage and quality gates

**Status:** Verified FEAT-003 Enterprise CI/CD & Quality Baseline (`feat/003-24-final-verification`).

## Cumulative Verification Results (FEAT-003)
| Suite | Command | Collected / Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| Backend Full Suite + Coverage | `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --cov=app --cov-report=term-missing` | **116 tests** (`3,646` stmts) | **116 PASSED, 0 failed, 0 skipped** | **`61.14%`** coverage (`>= 60.0%` ratchet); `10` third-party warnings only (`0` owned warnings) |
| Backend Quality & SAST | `ruff check`, `mypy`, `bandit -c pyproject.toml -r app main.py` | `app/` (`57` typed enterprise files) & `tests/` | **0 errors / 0 Bandit issues** | Ruff + Mypy ratchet + Bandit CI report enforced |
| Frontend Unit Tests + Coverage | `npm run test:coverage` | `frontend/tests/*.test.mjs` | **5 PASSED, 0 failed** | **`100.00%`** line coverage (`httpClient.js`, `translations.js`) |
| Frontend ESLint | `npm run lint` (`eslint . --max-warnings 0`) | All `frontend/src/**` | **0 errors, 0 warnings** | Resolved all 18 retained warnings; `--max-warnings 0` enforced |
| Frontend Prod Build | `npm run build` | `vite 8.0.9` | **PASSED on Linux CI** | Local Windows App Control blocks native `rolldown-binding.win32-x64-msvc.node` |
| Playwright Chromium E2E | `npm run test:e2e` (`e2e-ci`) | `e2e/tests/smoke-workflows.spec.mjs` | **3 PASSED in CI** | Runs against live FastAPI + `mongo:7` + Vite `preview` |
| Secret Scanning & SCA Gates | `scripts/run-secret-scan.py` & `scripts/run-sca-audit.py` + `gitleaks v8.24.2` | Tree + PR diff + PyPI + npm (`prod` + `dev`) | **PASS** | `0` npm vulns; `2` unexpired JWT exceptions (`python-jose`, `ecdsa`) until `2027-03-31` |
| Container, Trivy, SBOM & ZAP DAST | `.github/workflows/container.yml` | Dockerfiles, Compose, images, ZAP DAST | **PASS in CI** | Non-root UIDs, `0` IaC/CRITICAL CVEs, CycloneDX/SPDX SBOMs, `0` ZAP High alerts |

## Retained ESLint Warnings (18 pre-existing, non-blocking)
- Unused variables/imports (`notifLoading`, `useEffect`, `navigate`, `errorMessage`, `aiGetWorkerRecommendations`, `t`, `verifyMagicLink`, `googleLoading`, `detailsTask`, `clearAuth`, `markJobComplete`, `applications`).
- Hook dependency array warnings (`LanguageContext.jsx:50`, `Profile.jsx:192`, `WorkerDashboard.jsx:119`) and `react-refresh/only-export-components` (`LanguageContext.jsx:60`). Left untouched to avoid unnecessary refactoring during FEAT-001.

## CI Pipeline Fixes Applied (`.github/workflows/ci.yml`)
1. Added `services: mongodb: image: mongo:7` on `backend-ci`.
2. Changed `pytest -p no:cacheprovider -v` -> `python -m pytest -p no:cacheprovider -v` (fixes `ModuleNotFoundError: No module named 'app'`).
3. Added `npm run lint` to `frontend-ci` and `secret-scan` job.
4. Enabled `pull_request` trigger on `feat/**` branches.
