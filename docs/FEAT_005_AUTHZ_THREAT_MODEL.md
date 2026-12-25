# FEAT-005 Authorization & Access Control Threat Model

**Baseline Revision:** `9a57820ff14867fca0800bca883e1b52da529fad` (`PR #174`, Task `001`) on `main` `c5db3191`  
**Methodology:** STRIDE + OWASP API Security Top 10 (`API1` BOLA, `API3` BOPLA, `API5` BFLA) + OWASP ASVS Access Control  
**Scope:** Centralized `app/modules/authorization/` domain/policy engine, FastAPI `/auth`, `/user`, `/client`, `/worker`, `/tasks`, `/applications`, `/reviews`, `/chat`, `/notifications`, `/recommendations`, `/ai`, `/uploads`, `/admin`, `/health/diagnostics`, and `/api/v1/*` routes, MongoDB `authz_role_grants` / `authz_audit_logs` / `authz_policy_meta`, and React frontend permission guards.

---

## 1. Trust Boundaries, Assets & Attack Surfaces

### 1.1 Trust Boundaries
1. **TB-1 Untrusted Client UI & Requests -> FastAPI Dependency Layer:** Client-sent roles, `admin_role`, `user_id`, `organization_id`, `scope_type`, and React UI visibility are strictly **untrusted**. Frontend guards improve UX only; server-side enforcement is authoritative.
2. **TB-2 Authentication Dependency -> Policy Resolver & Engine:** Verified JWT + `auth_sessions` identity (`get_current_user`) resolves authoritative principal attributes (`role`, `admin_role`, `status`, effective DB `authz_role_grants`, current `policy_version`) inside `PrincipalAuthorizationResolver`.
3. **TB-3 Policy Evaluator -> Resource Handlers & Database Queries:** Resource-level authorization verifies `ResourceFacts` (`client_id`, `assigned_worker_id`, `owner_id`, application/completion/dispute eligibility) before returning or mutating MongoDB documents.
4. **TB-4 Platform Admin -> Governance & Audit Surfaces:** Privileged operations (`POST /admin/invite`, `PUT /admin/admins/{id}/role`, `/admin/authz/*`) require `SUPER_ADMIN` / explicit `authz:*` permissions, recent interactive auth (`require_recent_auth`), self-modification prohibition, and immutable last-`SUPER_ADMIN` safety.

### 1.2 Protected Assets
- Role & permission bindings (`users.role`, `users.admin_role`, `authz_role_grants`, `authz_policy_meta.version`).
- Private business records: task private contact details, digital invoices (`/tasks/{id}/invoice`), job progress/dispute mutations, private uploaded files (`/uploads/private/{file_id}`), task chats, notifications, and admin audit events.
- Administrative control plane & security logs (`/admin/admins*`, `/admin/security-events`, `/admin/authz/*`, `/health/diagnostics`).

---

## 2. Authorization Threat Matrix & Control Mapping

| Threat ID | Threat Scenario | Observed Codebase Gap / Attack Vector | Required FEAT-005 Control | Mapped Tests (Implemented in Tasks `004–030`) |
| --- | --- | --- | --- | --- |
| **AUTHZ-THR-01** | **Broken Object Level Authorization (BOLA / IDOR) on Invoices** | `GET /tasks/{task_id}/invoice` checks only `get_current_user` (`task_routes.py:561`), leaking client/worker names and amounts to arbitrary users. | Require `invoice:read` permission plus `ResourceFacts` check (`is_task_client` OR `is_assigned_worker` OR authorized admin); deny strangers `403`. | `test_task_lifecycle_and_invoice_authz.py`, `test_role_action_idor_matrix.py` |
| **AUTHZ-THR-02** | **Broken Function Level Authorization on Job Disputes** | `POST /worker/jobs/{task_id}/dispute` accepts any logged-in user (`worker_routes.py:555`), letting strangers force any task to `DISPUTED`. | Require `task:dispute` plus task participant (`client_id`, `assigned_worker_id`) or authorized support/admin role; return `403` otherwise. | `test_client_and_worker_route_authz.py`, `test_role_action_idor_matrix.py` |
| **AUTHZ-THR-03** | **Vertical Admin Sub-Role Privilege Escalation** | `admin_routes.py` uses flat `ADMIN_ONLY = require_roles(["ADMIN"])`; `SUPPORT_ADMIN` or `VERIFICATION_ADMIN` can invite admins or self-promote via `PUT /admin/admins/{id}/role`. | Enforce granular sub-role permission mappings (`SUPER_ADMIN`, `ADMIN`, `SUPPORT_ADMIN`, `VERIFICATION_ADMIN`), require `require_recent_auth`, forbid modifying self, and protect last active `SUPER_ADMIN`. | `test_admin_subrole_escalation.py`, `test_bootstrap_and_grant_safety.py` |
| **AUTHZ-THR-04** | **Client-Trusted Scope or Cross-Tenant Confusion** | Future multi-tenant organization headers/query/body fields could be spoofed to assume cross-organization grants before `FEAT-006`. | Explicit `ScopeType` (`PLATFORM`, `ORGANIZATION`, `SELF`, `RESOURCE`) + `TenantContext` failing closed on unverified org scope (`Seed 077–082`); ignore client-supplied scope claims. | `test_scope_and_tenant_readiness.py` |
| **AUTHZ-THR-05** | **Stale Grant Replay After Revocation / Demotion / Suspension** | Cached or static token role claims outliving a role revocation, explicit `deny` grant, or user suspension. | Authoritative DB principal resolution with explicit `deny` precedence, suspended/disabled fail-closed denial, and `policy_version` bump invalidating cached effective grants (`Task 010, 015`). | `test_policy_cache_invalidation.py`, `test_authz_concurrency.py` |
| **AUTHZ-THR-06** | **Broken Object Property Level Access / Unscoped Trust Breakdown** | `GET /ai/trust-score/{user_id}` (`ai_routes.py:114`) allows any authenticated user to query trust breakdown for arbitrary IDs. | Evaluate target visibility via `trust:read` + public active worker / self / authorized admin policy rules without breaking legitimate matching/profile flows. | `test_private_file_and_ml_authz.py` |
| **AUTHZ-THR-07** | **Compatibility / Legacy Route Authorization Drift** | Dual `/api/v1/*` and legacy `/auth`, `/tasks`, `/client`, `/worker` routes diverging in role/ownership enforcement (`BUSINESS` locked out of `/client/*` & `/tasks`). | Shared DI authorization dependencies across both `/api/v1/*` and legacy routes (`BUSINESS` parity with `CLIENT`), plus automated FastAPI route inventory & policy coverage drift test. | `test_authz_policy_coverage.py`, `test_role_action_idor_matrix.py` |
| **AUTHZ-THR-08** | **Over-Privileged Last-Admin Lockout or Unaudited Policy Change** | Removing/revoking the sole remaining `SUPER_ADMIN` bricks governance; silent role changes hinder forensics. | Atomic active `SUPER_ADMIN` guard blocking sole-super-admin revocation/demotion (`Task 011, 013, 018, 024`) + redacted `authz_audit_logs` on grant, revoke, policy change & denied access (`Task 010, 014`). | `test_admin_subrole_escalation.py`, `test_mongo_authz_audit.py` |
| **AUTHZ-THR-09** | **Frontend Guard Bypass / UI Privilege Leakage** | Relying solely on React `<ProtectedRoute>` or hiding buttons to enforce permissions; exposing broken 403 paths. | Centralized server-fetched effective permissions (`GET /auth/me/permissions`), accessible `<Forbidden />` route, `<PermissionGate>`, disabled state cues — never relied on for server security. | `permissionHelpers.test.mjs`, `authz-rbac-workflows.spec.mjs` |
