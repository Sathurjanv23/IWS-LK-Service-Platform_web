# 07 | Test coverage and quality gates

**Status:** Verified FEAT-006 Multi-Tenant Organization Quality Assurance Baseline (`feat/006-038-final-assurance-and-docs`).

## Cumulative Verification Results (FEAT-006)
| Suite | Command | Collected / Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| Backend Full CI Suite (`mongo:7`) | CI `Backend CI` (`52268877291`, job `161640603268`) | **388 tests** (`12,462` stmts, `1,591` missed) | **388 PASSED, 0 failed, 0 skipped (`87.08s`)** | **`87.23%`** coverage (`>= 60.0%` required); `2,082` third-party/deprecation warnings |
| Backend Local Isolated Suite (`mongomock`) | `.\.venv\Scripts\python.exe -m pytest tests/unit tests/contract tests/architecture tests/security/test_org_isolation_matrix.py ... -q` | `177` isolated unit/arch/contract/security/org-integration tests | **177 PASSED, 0 failed, 0 skipped (`28.19s`)** | Tests requiring live `localhost:27017` verified cleanly in CI (`388/388`) |
| Backend Architecture, Quality, Typing & SAST | `ruff check`, `mypy`, `bandit -c pyproject.toml -r app main.py`, `tests/architecture/` | CI Ruff scope, `130` Mypy files, `27,558` Bandit LOC | **0 errors / 0 Bandit issues / 0 policy drift** | Zero `require_roles(...)` route calls; 100% route policy & OpenAPI `/api/v1` parity coverage |
| Frontend Unit Tests + Coverage | `npm run test:coverage` | `frontend/tests/*.test.mjs` | **34 PASSED, 0 failed** | **`95.79%`** line / `64.78%` branch / `96.00%` func (`organizationHelpers` `96.44%`, `permissionHelpers`, `authStateHelpers`, `httpClient`, `webauthnBrowser`, `passwordPolicy`, `translations`) |
| Frontend ESLint & Prod Build | `npm run lint` local + `Frontend CI` (`52268877291`) | All `frontend/src/**` + `vite` build (`2,301` modules) | **0 errors, 0 warnings; Linux Vite build PASSED (`1.98s`)** | Native Windows App Control blocks `rolldown-binding.win32-x64-msvc.node`; Linux CI & container builds green |
| Playwright Chromium E2E | `npm run test:e2e` (`CI` `52268877291`, job `161640603036`) | `e2e/tests/*.spec.mjs` (`13` tests) | **13 PASSED in CI (`16.7s`)** | Live FastAPI + `mongo:7` + SMTP sink + Vite preview: 2 FEAT-006 multi-tenant & isolation tests + 4 authz + 4 auth + 3 smoke tests |
| Secret Scanning & SCA Gates | `scripts/run-secret-scan.py` + `CI SCA Gate` (`52268877152`) | Tree + Python pkgs + npm (`prod` + `dev`) | **PASS** | `0` unapproved vulns; `1` `PENDING_OWNER_APPROVAL` `pillow==13.0.0` `CVE-2026-137940` (`exp: 2027-03-31`); `0` npm vulns |
| Container, Trivy, SBOM & ZAP DAST | `.github/workflows/container.yml` (`52268877330`) | Dockerfiles, Compose, images, ZAP DAST | **PASS in CI (`3m26s`)** | Verified green on `PR #245` (`1f81a4d`) |

## Retained ESLint Warnings (18 pre-existing, non-blocking)
- Unused variables/imports (`notifLoading`, `useEffect`, `navigate`, `errorMessage`, `aiGetWorkerRecommendations`, `t`, `verifyMagicLink`, `googleLoading`, `detailsTask`, `clearAuth`, `markJobComplete`, `applications`).
- Hook dependency array warnings (`LanguageContext.jsx:50`, `Profile.jsx:192`, `WorkerDashboard.jsx:119`) and `react-refresh/only-export-components` (`LanguageContext.jsx:60`). Left untouched to avoid unnecessary refactoring during FEAT-001.

## CI Pipeline Fixes Applied (`.github/workflows/ci.yml`)
1. Added `services: mongodb: image: mongo:7` on `backend-ci`.
2. Changed `pytest -p no:cacheprovider -v` -> `python -m pytest -p no:cacheprovider -v` (fixes `ModuleNotFoundError: No module named 'app'`).
3. Added `npm run lint` to `frontend-ci` and `secret-scan` job.
4. Enabled `pull_request` trigger on `feat/**` branches.
