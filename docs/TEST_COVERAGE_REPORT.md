# 07 | Test coverage and quality gates

**Status:** Verified FEAT-004 Enterprise Identity & Quality Assurance Baseline (`feat/004-064-final-assurance-and-docs`).

## Cumulative Verification Results (FEAT-004)
| Suite | Command | Collected / Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| Backend Full Suite + Coverage | `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --cov=app --cov-report=term` | **256 tests** (`7,669` stmts) | **256 PASSED, 0 failed, 0 skipped** | **`77.95%`** coverage (`>= 60.0%` required); `1,006` third-party deprecation warnings |
| Backend API & Repository Contracts | `.\.venv\Scripts\python.exe -m pytest tests/contract -p no:cacheprovider -v` | `tests/contract/` (`13` tests) | **13 PASSED, 0 failed, 0 skipped** | Enforces `/auth/*` vs `/api/v1/auth/*` parity, response redaction, OpenAPI & protocol contracts |
| Backend Quality, Typing & SAST | `ruff check`, `mypy`, `bandit -c pyproject.toml -r app main.py` | CI Ruff scope, `91` Mypy files, `15,314` Bandit LOC | **0 errors / 0 Bandit issues** | `0` `#nosec` skipped lines; Ruff scope covers `core/shared/bootstrap/api/infrastructure/modules` + tests |
| Frontend Unit Tests + Coverage | `npm run test:coverage` | `frontend/tests/*.test.mjs` | **19 PASSED, 0 failed** | **`98.87%`** line / `76.15%` branch / `92.86%` func (`authStateHelpers`, `httpClient`, `webauthnBrowser`, `passwordPolicy`, `translations`) |
| Frontend ESLint | `npm run lint` (`eslint . --max-warnings 0`) | All `frontend/src/**` | **0 errors, 0 warnings** | All pre-existing warnings resolved; `--max-warnings 0` enforced |
| Frontend Prod Build | `npm run build` (`Frontend CI` `51760056528`) | `vite` production bundle | **PASSED on Linux CI (`22s`)** | Local Windows App Control blocks native `rolldown-binding.win32-x64-msvc.node` |
| Playwright Chromium E2E | `npm run test:e2e` (`e2e-ci` PR `#172` `7f18de2`) | `e2e/tests/*.spec.mjs` (`7` tests) | **7 PASSED in CI (`10.4s`)** | Live FastAPI + `mongo:7` + Vite `preview` + `smtpSink.py`: registration/OTP/session/logout, MFA TOTP, password reset w/ URL scrub, CDP WebAuthn passkey, plus smoke/RBAC/EN-TA-SI |
| Secret Scanning & SCA Gates | `scripts/run-secret-scan.py` & `scripts/run-sca-audit.py` + `gitleaks v8.24.2` | Tree + `101` Python pkgs + npm (`prod` + `dev`) | **PASS** | `0` unapproved vulns (`PYSEC-2026-4298`/`1325` eliminated); `1` `PENDING_OWNER_APPROVAL` `pillow==13.0.0` `CVE-2026-137940` (`exp: 2027-03-31`); `0` npm vulns |
| Container, Trivy, SBOM & ZAP DAST | `.github/workflows/container.yml` (`PR #172` `51760056641`) | Dockerfiles, Compose, images, ZAP DAST | **PASS in CI (`3m33s`)** | Verified green on `PR #172` cumulative head (`7f18de2`) |

## Retained ESLint Warnings (18 pre-existing, non-blocking)
- Unused variables/imports (`notifLoading`, `useEffect`, `navigate`, `errorMessage`, `aiGetWorkerRecommendations`, `t`, `verifyMagicLink`, `googleLoading`, `detailsTask`, `clearAuth`, `markJobComplete`, `applications`).
- Hook dependency array warnings (`LanguageContext.jsx:50`, `Profile.jsx:192`, `WorkerDashboard.jsx:119`) and `react-refresh/only-export-components` (`LanguageContext.jsx:60`). Left untouched to avoid unnecessary refactoring during FEAT-001.

## CI Pipeline Fixes Applied (`.github/workflows/ci.yml`)
1. Added `services: mongodb: image: mongo:7` on `backend-ci`.
2. Changed `pytest -p no:cacheprovider -v` -> `python -m pytest -p no:cacheprovider -v` (fixes `ModuleNotFoundError: No module named 'app'`).
3. Added `npm run lint` to `frontend-ci` and `secret-scan` job.
4. Enabled `pull_request` trigger on `feat/**` branches.
