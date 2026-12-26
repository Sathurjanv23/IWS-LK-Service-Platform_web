# IWS.LK — FEAT-006 Baseline & Preflight Report

- **Target Feature:** `FEAT-006` — Multi-Tenant Organization Foundation
- **Audit Branch:** `feat/006-001-baseline-preflight`
- **Verified `origin/main` Base SHA:** `598249ed8bd9dac7412636d27bc426f3f0cdbb97` (Merge of `PR #204`)
- **Open Pull Requests Before Start:** `0`

---

## 1. Predecessor Verification (`FEAT-005` on `origin/main`)

Live GitHub workflow verification on `origin/main` (`598249ed8bd9dac7412636d27bc426f3f0cdbb97`):

| Workflow | Run ID | Status | Trigger |
|---|---|---|---|
| `IWS.LK DevSecOps Security Pipeline` | `51890343909` | `success` | `push` (`main`) |
| `IWS.LK CI/CD Pipeline` | `51890343939` | `success` | `push` (`main`) |
| `IWS.LK Container & DAST Pipeline` | `51890343961` | `success` | `push` (`main`) |

### Baseline Sub-Role UI Defect Identified & Remediated in Task `001`

Prior `main` push run `51889084677` (`Merge pull request #203`) surfaced a latent timing-sensitive UI isolation bug in `e2e/tests/authz-rbac-workflows.spec.mjs`:

- **Root Cause:** `backend/app/modules/authorization/catalog.py` assigns `Permission.AUDIT_LOG_READ` to `RoleId.VERIFICATION_ADMIN` (for the dedicated `Audit Logs` tab), while `frontend/src/pages/AdminDashboard.jsx` evaluated `canViewGovernance` using `[PERMISSIONS.AUTHZ_POLICY_READ, PERMISSIONS.AUDIT_LOG_READ, PERMISSIONS.SECURITY_AUDIT_READ]`. When `/auth/me/permissions` resolved before the Playwright assertion, `VERIFICATION_ADMIN` received the `Access Governance` tab unexpectedly.
- **Task `001` Fix:** Added `GOVERNANCE_PANEL_PERMISSIONS` (`AUTHZ_POLICY_READ`, `AUTHZ_POLICY_GRANT`, `AUTHZ_POLICY_REVOKE`, `AUTHZ_POLICY_MANAGE`, `SECURITY_AUDIT_READ`) and `canAccessAuthzGovernancePanel(snapshot)` in `frontend/src/utils/permissionHelpers.js`, switched `AdminDashboard.jsx` to `canAccessAuthzGovernancePanel(permissionSnapshot)`, and added regression test coverage in `frontend/tests/permissionHelpers.test.mjs`.

---

## 2. Live Local Verification Results (Post-Edit on `feat/006-001-baseline-preflight`)

| Check Suite | Command Scope | Outcome | Notes / Environment Boundary |
|---|---|---|---|
| Frontend unit tests & coverage | `npm run test:coverage` | `26 passed, 0 failed` | `95.45%` line, `70.46%` branch, `94.20%` func coverage |
| Frontend lint | `npm run lint` (`eslint . --max-warnings 0`) | `0 errors, 0 warnings` | Clean pass |
| Frontend production build | `npm run build` | Not run locally on Windows | Native Rolldown binary blocked locally by Windows Application Control; verified in Linux `Frontend CI` and `Container Build & Runtime Gate` |
| Backend Ruff (CI-configured scope) | `ruff check app/core app/shared app/bootstrap app/api app/infrastructure app/modules tests/unit tests/integration tests/contract tests/security tests/architecture main.py` | `0 errors` (`All checks passed!`) | Legacy pre-modular files outside CI Ruff scope (`app/database.py`, `app/ml/*`, legacy `tests/*.py`) still emit 80 style/import warnings |
| Backend Mypy | `python -m mypy` | `0 errors` (`140` files checked) | Clean pass |
| Backend architecture, contract & unit suites | `pytest -q tests/architecture tests/contract tests/unit` | `123 passed, 0 failed` (`31.35s`, `61` warnings) | Clean pass using isolated fixtures/`mongomock` |
| Backend security & selected authz integration | `pytest -q tests/security tests/integration/test_authz_admin_api.py tests/integration/test_admin_subrole_and_escalation_authz.py` | `58 passed, 1 failed` (`30.06s`) | `test_registration_hardening.py` fails locally (`502` after `3059.74ms` server selection timeout) because no local `localhost:27017` `mongod` service is running; CI runs against `mongo:7` |
| Secret scanner & self-test | `python scripts/run-secret-scan.py --self-test` & `scripts/run-secret-scan.py` | `PASS` | Zero tracked secret patterns detected |

---

## 3. Existing Repository Architecture & FEAT-006 Readiness Inventory

- **Backend Module Layout (`backend/app/modules/`):** `administration`, `authorization`, `identity`, `jobs`, `marketplace`, `notifications`, `trust`, `workers`. No `organizations` module exists yet.
- **Pre-Built Authorization Hooks (`VERIFIED_IMPLEMENTED`):**
  - `backend/app/modules/authorization/scope.py`: `ScopeType` (`PLATFORM`, `TENANT`, `RESOURCE`, `SELF`), `GrantScope`, `TenantContext` (`unverified`, `verified`), `TenantProofProvider` protocol, and `assert_tenant_access_ready`.
  - `docs/architecture/adr/ADR-014-tenant-scope-and-fail-closed-boundaries.md`.
- **Architecture & Security Gates Confirmed Active:**
  - `backend/tests/architecture/test_architecture_rules.py` (Clean Architecture import direction).
  - `backend/tests/architecture/test_authz_policy_coverage.py` (every FastAPI route requires explicit authorization dependency).
  - `backend/tests/contract/test_authz_openapi_contracts.py` (root route parity with `/api/v1`).

---

## 4. Unresolved Security Findings & Operational Constraints

1. **`SEC-001` (Production Deployment Blocker):** Historical pre-PR `#2` Google OAuth client secret exposure rotation remains unconfirmed by the repository owner. Production deployment remains **BLOCKED**.
2. **`pillow==13.0.0` (`CVE-2026-137940`):** Existing Python SCA exception in CI remains `PENDING_OWNER_APPROVAL` (expiry `2027-03-31`); not owner-approved.
3. **Full Backend `mongo:7` Suite, Vite Production Build, Trivy, SBOM, OWASP ZAP, and Playwright E2E:** Verified in GitHub Actions Linux CI on every push and pull request (`6/6` required checks).
