# IWS.LK — FEAT-007 Baseline & Preflight Report

- **Target Feature:** `FEAT-007` — Worker Profile & Verification
- **Audit Branch:** `feat/007-001-baseline-preflight`
- **Verified `origin/main` Base SHA:** `5c751ea61e511a59af5a83abfcb7437b2209fe49` (Merge of `PR #246`, `FEAT-006 Task 038`; `73ef007` verified ancestor)
- **Open Pull Requests Before Start:** `0`

---

## 1. Predecessor Verification (`FEAT-006` on `origin/main`)

Live GitHub workflow verification on `origin/main` (`5c751ea61e511a59af5a83abfcb7437b2209fe49`):

| Workflow | Run ID | Status | Jobs Verified |
|---|---|---|---|
| `IWS.LK CI/CD Pipeline` | `52271551122` | `success` | `Backend CI (FastAPI & Pytest)`, `Frontend CI (React, Vite & Lint)`, `E2E Browser Tests (Playwright)` |
| `IWS.LK DevSecOps Security Pipeline` | `52271551110` | `success` | `Secret Scanning Gate`, `SCA Dependency Security Gate` |
| `IWS.LK Container & DAST Pipeline` | `52271551167` | `success` | `Container Build & Runtime Gate` (Trivy, SBOM, OWASP ZAP DAST) |

---

## 2. Live Local Baseline Verification (`5c751ea`)

| Check Suite | Command Scope | Outcome | Notes / Environment Boundary |
|---|---|---|---|
| Frontend unit tests & coverage | `npm run test:coverage` | `34 passed, 0 failed` | `95.79%` line, `64.78%` branch, `96.00%` func coverage |
| Frontend lint | `npm run lint` (`eslint . --max-warnings 0`) | `0 errors, 0 warnings` | Clean pass |
| Frontend production build | `npm run build` | Verified in Linux CI | Native Windows Rolldown binding blocked locally by Windows Application Control; verified in `Frontend CI` and `Container Build & Runtime Gate` |
| Backend Ruff (CI scope) | `python -m ruff check app/core app/shared app/bootstrap app/api app/infrastructure app/modules tests/unit tests/integration tests/contract tests/security tests/architecture main.py` | `0 errors` (`All checks passed!`) | Clean pass |
| Backend Mypy | `python -m mypy` | `0 errors` (`130` source files) | Clean pass |
| Backend architecture, contract & unit suites | `python -m pytest -q tests/architecture tests/contract tests/unit -p no:cacheprovider` | `146 passed, 0 failed` (`29.56s`) | Clean pass |
| Secret scanner & self-test | `python scripts/run-secret-scan.py --self-test` & `scripts/run-secret-scan.py` | `PASS` | Zero tracked secret patterns detected |

---

## 3. Working Tree & Artifact Triage

- **Modified `.gitignore`:** Contains local-only private AI prompt exclusions (`/docs/ai-prompts/`, `ai-prompts/`, prompt pack patterns). Preserved uncommitted and never staged.
- **Untracked `sca-report.json` & `sca-report.md`:** Temporary local outputs generated on `2026-12-09` by `scripts/run-sca-audit.py`. Never staged or committed; preserved untracked locally.

---

## 4. Unresolved Security Findings & Operational Constraints

1. **`SEC-001` (Production Deployment Blocker):** Owner rotation of pre-PR `#2` Google OAuth client secret remains unconfirmed. Production deployment remains **BLOCKED**.
2. **`pillow==13.0.0` (`CVE-2026-137940`):** Existing Python SCA exception remains `PENDING_OWNER_APPROVAL` (expires `2027-03-31`); not owner-approved.
3. **Full Backend `mongo:7` Suite, Vite Production Build, Trivy, SBOM, OWASP ZAP, and Playwright E2E:** Verified in GitHub Actions Linux CI on every push and pull request (`6/6` required checks).
