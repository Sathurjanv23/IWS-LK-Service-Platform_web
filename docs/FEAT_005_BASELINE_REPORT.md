# FEAT-005 Baseline & Authorization Reconciliation Report

**Preflight Date:** 2026-12-25  
**Verified `origin/main` SHA:** `c5db3191203e594347bfdcd9818e6f4b3b96a9da` (`PR #173` merged `2026-12-25T09:20:10Z`)  
**Open Pull Requests at Baseline Start:** `0` (`#98–#155`, `#164–#173` all verified merged in `origin/main`)  
**R10 Gate Status:** **`READY_TO_START`** (`FEAT-005`); Production Deployment Gate: **`BLOCKED`** (`SEC-001` owner OAuth rotation pending)

---

## 1. Confirmed Post-Merge `origin/main` Verification (`c5db3191`)

| Check / Workflow | Run / Scope | Status | Evidence |
| --- | --- | --- | --- |
| `PR #172` & `PR #173` Ancestry | `git merge-base --is-ancestor` against `origin/main` | **VERIFIED** | `7f18de2` (`#172`) & `92323b2` (`#173`) both included in `c5db3191` |
| `IWS.LK DevSecOps Security Pipeline` | Run `51761987485` | **SUCCESS** | Secret Scanning + SCA Dependency Security Gate passed |
| `IWS.LK CI/CD Pipeline` | Run `51761987424` | **SUCCESS** | Backend CI (`256` pytest, `77.95%`), Frontend CI (`19/19` tests, `0` ESLint warnings, Vite build), E2E Playwright (`7` passed) |
| `IWS.LK Container & DAST Pipeline` | Run `51761987405` | **SUCCESS** | Docker build, non-root runtime, Trivy CVE/IaC, SBOM checksums, OWASP ZAP DAST |
| Root Temporary Report Triage | Untracked `sca-report.json` / `sca-report.md` | **TEMP LOCAL OUTPUT** | Generated `2026-12-09` (`94` pkgs) by `scripts/run-sca-audit.py`; never committed in Git; preserved untracked/uncommitted |
| Private Prompt Protection | `.gitignore` local diff | **PRESERVED** | `/docs/ai-prompts/` excluded cleanly (`git ls-files docs/ai-prompts` empty) |

---

## 2. Live Codebase Authorization Audit & Gap Classification

### 2.1 Existing Controls (`VERIFIED_IMPLEMENTED`)
- `get_current_user` (`app/utils/auth.py`): JWT verification, `Suspended`/`Disabled` blocking (`403`), active `auth_sessions` check, `tokens_valid_after` invalidation (`401`), `request.state.auth_authenticated_at`, `require_recent_auth(15)`.
- Coarse `require_roles(allowed_roles)` (`app/utils/auth.py`) and `ActorContext` (`app/shared/context.py`).
- Private upload ownership / task participant check (`/uploads/private/{file_id}` in `backend/main.py:80-117`) and authenticated `/uploads/profile-photos/{filename}`.
- `/health/diagnostics` restricted via `require_roles(["ADMIN", "SUPER_ADMIN"])`.

### 2.2 Partial & Inconsistent Controls (`PARTIAL`)
1. **`BUSINESS` Role Parity Gap:** `Register.jsx` and `otp_auth_service.py` permit registration as `BUSINESS`, yet `client_routes.py`, `task_routes.py`, `application_routes.py`, `user_routes.py` (`/user/dashboard/client`), `recommendation_routes.py` (`/recommendations/top-workers`), `TaskApplicationService.create_task`, `authStateHelpers.js`, and `App.jsx` restrict client endpoints/pages strictly to `CLIENT`/`ADMIN`, locking `BUSINESS` users out (`403`).
2. **Flat `ADMIN_ONLY` Without `admin_role` Enforcement:** `admin_routes.py` & `AdminDashboard.jsx` recognize `SUPER_ADMIN`, `ADMIN`, `SUPPORT_ADMIN`, and `VERIFICATION_ADMIN`, yet every `/admin/*` route uses `ADMIN_ONLY = require_roles(["ADMIN"])`. Any non-super admin can call `POST /admin/invite`, `PUT /admin/admins/{id}/role`, `PUT /admin/admins/{id}/status`, and read `GET /admin/security-events`, creating a vertical self-escalation path and lacking last-`SUPER_ADMIN` / `require_recent_auth` guards.
3. **Ad-Hoc Inline Checks Without Central Catalog or Audit:** Route modules mix `require_roles` with inline `role != "ADMIN"` checks without a typed permission catalog, deny-by-default evaluator, persistent grant/revocation history, or structured authorization audit events.

### 2.3 Missing Controls & Confirmed IDOR Findings (`NOT_IMPLEMENTED`)
1. **`GET /tasks/{task_id}/invoice` IDOR (`backend/app/routes/task_routes.py:561`):** Depends solely on `get_current_user`; any authenticated stranger can retrieve any task's invoice (client name, worker name, amount).
2. **`POST /worker/jobs/{task_id}/dispute` IDOR (`backend/app/routes/worker_routes.py:555`):** Depends solely on `get_current_user` with zero ownership or participant check; any authenticated non-participant can force any task into `DISPUTED` status.
3. **`GET /ai/trust-score/{user_id}` (`backend/app/routes/ai_routes.py:114`):** Exposes trust-score computation for any arbitrary user ID using only `get_current_user` without self/public-worker/admin policy evaluation.
4. **No Tenant-Readiness Scope Abstraction:** No `ScopeType` / fail-closed `TenantContext` interface yet exists ahead of `FEAT-006`.
5. **No Frontend Permission Context or Forbidden Page:** `App.jsx` redirects unauthorized roles silently to dashboard instead of rendering a clear `<Forbidden />` experience when denied a specific route/capability, and `AdminDashboard.jsx` renders grant/role controls without permission gating.

---

## 3. FEAT-005 Candidate Seed Reconciliation Summary (`Seeds 001–118`)
- **`VERIFIED_IMPLEMENTED` (Preserved, integrated):** Base user authentication & suspension blocking (`FEAT-004`), private file participant check (`SEC-002`), `/health/diagnostics` role check (`FEAT-002`).
- **`PARTIAL` / `NOT_IMPLEMENTED` (Scheduled in `Tasks 001–031`):** All permission catalog (`001–008`), policy engine (`009–016`), role/migration (`017–024`), persistence (`025–032`), API/ownership/IDOR (`033–050`), grant admin (`051–059`), policy audit (`060–067`), frontend permission UI (`068–076`), fail-closed tenant-readiness contracts (`077–084`), regression matrix (`085–093`), and operational/policy-drift assurance (`094–118`).
- **Deferred to Later Features (Documented Scope Boundary):** Actual multi-tenant organization creation/membership collections (`FEAT-006`); transactional booking/payment permissions (`FEAT-011`, `FEAT-014`).
