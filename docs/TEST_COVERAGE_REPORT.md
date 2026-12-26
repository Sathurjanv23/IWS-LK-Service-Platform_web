# 07 | Test coverage and quality gates

**Status:** Verified FEAT-005 Enterprise Authorization & Quality Assurance Baseline (`feat/005-031-final-assurance-and-docs`).

## Cumulative Verification Results (FEAT-005)
| Suite | Command | Collected / Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| Backend Full CI Suite (`mongo:7`) | CI `Backend CI` (`51888608859`, job `160424509906`) | **335 tests** (`9,487` stmts, `1,366` missed) | **335 PASSED, 0 failed, 0 skipped (`72.19s`)** | **`85.60%`** coverage (`>= 60.0%` required); `1,906` third-party/deprecation warnings |
| Backend Local Isolated Authz Suite | `.\.venv\Scripts\python.exe -m pytest -q ...` (`mongomock`) | `157` isolated unit/arch/contract/security/integration tests | **157 PASSED, 0 failed, 0 skipped (`40.94s`)** | Tests requiring live `localhost:27017` verified cleanly in CI (`335/335`) |
| Backend API & Repository Contracts | `.\.venv\Scripts\python.exe -m pytest -q tests/contract` | `tests/contract/` (`22` tests) | **22 PASSED, 0 failed, 0 skipped (`24.41s`)** | Enforces `/auth/me/permissions`, `/admin/authz/*`, `/api/v1` parity, redaction, DI & protocol contracts |
| Backend Architecture, Quality, Typing & SAST | `ruff check`, `mypy`, `bandit -c pyproject.toml -r app main.py`, `tests/architecture/` | CI Ruff scope, `107` Mypy files, `20,473` Bandit LOC | **0 errors / 0 Bandit issues / 0 policy drift** | Zero `require_roles(...)` route calls; 100% route policy coverage vs documented allowlist |
| Frontend Unit Tests + Coverage | `npm run test:coverage` | `frontend/tests/*.test.mjs` | **25 PASSED, 0 failed** | **`95.43%`** line / `70.36%` branch / `94.12%` func (`permissionHelpers`, `authStateHelpers`, `httpClient`, `webauthnBrowser`, `passwordPolicy`, `translations`) |
| Frontend ESLint & Prod Build | `npm run lint` local + `Frontend CI` (`51888608859`) | All `frontend/src/**` + `vite` build | **0 errors, 0 warnings; Linux Vite build PASSED** | Native Windows App Control blocks `rolldown-binding.win32-x64-msvc.node`; Linux CI & container builds green |
| Playwright Chromium E2E | `npm run test:e2e` (`CI` `51888608859`, job `160424509661`) | `e2e/tests/*.spec.mjs` (`11` tests) | **11 PASSED in CI (`11.8s`)** | Live FastAPI + `mongo:7` + Vite `preview`: `BUSINESS` parity, `WORKER`/`VERIFICATION_ADMIN` `<Forbidden />` UI, spoofed 403s, `SUPER_ADMIN` governance lifecycle, plus 4 auth & 3 smoke tests |
| Secret Scanning & SCA Gates | `scripts/run-secret-scan.py` + `CI SCA Gate` (`51888608873`) | Tree + `99` Python pkgs + npm (`prod` + `dev`) | **PASS** | `0` unapproved vulns; `1` `PENDING_OWNER_APPROVAL` `pillow==13.0.0` `CVE-2026-137940` (`exp: 2027-03-31`); `0` npm vulns |
| Container, Trivy, SBOM & ZAP DAST | `.github/workflows/container.yml` (`51888608883`) | Dockerfiles, Compose, images, ZAP DAST | **PASS in CI (`3m44s`)** | Verified green on `PR #203` (`a94f1e1`) |

## Retained ESLint Warnings (18 pre-existing, non-blocking)
- Unused variables/imports (`notifLoading`, `useEffect`, `navigate`, `errorMessage`, `aiGetWorkerRecommendations`, `t`, `verifyMagicLink`, `googleLoading`, `detailsTask`, `clearAuth`, `markJobComplete`, `applications`).
- Hook dependency array warnings (`LanguageContext.jsx:50`, `Profile.jsx:192`, `WorkerDashboard.jsx:119`) and `react-refresh/only-export-components` (`LanguageContext.jsx:60`). Left untouched to avoid unnecessary refactoring during FEAT-001.

## CI Pipeline Fixes Applied (`.github/workflows/ci.yml`)
1. Added `services: mongodb: image: mongo:7` on `backend-ci`.
2. Changed `pytest -p no:cacheprovider -v` -> `python -m pytest -p no:cacheprovider -v` (fixes `ModuleNotFoundError: No module named 'app'`).
3. Added `npm run lint` to `frontend-ci` and `secret-scan` job.
4. Enabled `pull_request` trigger on `feat/**` branches.
