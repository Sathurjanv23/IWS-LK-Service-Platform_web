# FEAT-005 Master Plan — Enterprise Authorization & Permission Management

**Starting Verified `origin/main` SHA:** `c5db3191203e594347bfdcd9818e6f4b3b96a9da` (`PR #173` merged `2026-12-25T09:20:10Z`)  
**Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`  
**Workflow Model:** One focused commit & one PR per task (`001`–`031`); **all PRs target `main`**; sequential branch stacking; same-PR CI recovery; zero auto-merges; `FEAT-006` (organization memberships) out of scope.

---

## 1. Architecture & Security Goals
1. **Bounded Context (`app/modules/authorization/`):** Pure domain taxonomy (`PermissionAction`, `ResourceType`, `Permission`), versioned `RoleCatalog`, `ScopeType` / `TenantContext` fail-closed abstractions, `ResourceFacts` ownership predicates, deny-by-default `AuthorizationPolicyEngine` (explicit deny precedence over allow), grant validation rules (no self-escalation, no self-demotion, last `SUPER_ADMIN` invariant), and `AuthzAuditEvent` — zero FastAPI or PyMongo imports inside domain files.
2. **Persistence & Composition Root (`app/infrastructure/`, `app/bootstrap/providers.py`):** Additive MongoDB collections (`authz_role_grants`, `authz_audit_logs`, `authz_policy_meta`) with compound uniqueness and TTL indexes, `PrincipalAuthorizationResolver`, idempotent backfill/seed, and DI providers (`require_permission`, `require_any_permission`, enriched `ActorContext`).
3. **API Remediation & Backward Compatibility (`app/routes/`, `app/api/v1/`):**
   - Preserve `/auth/*`, `/api/v1/*`, existing user roles, and existing passing regression suites.
   - Reconcile `BUSINESS` role access parity with `CLIENT` across registration dashboards, task creation/management, and frontend route guards.
   - Enforce `admin_role` sub-role differentiation (`SUPER_ADMIN` vs `ADMIN` vs `SUPPORT_ADMIN` vs `VERIFICATION_ADMIN`) across `/admin/*` and `/health/diagnostics`, preventing self-escalation and protecting the last active `SUPER_ADMIN`.
   - Remediate confirmed IDOR/participant gaps on `GET /tasks/{task_id}/invoice`, `POST /worker/jobs/{task_id}/dispute`, and `/ai/trust-score/{user_id}`.
4. **Frontend Authorization & Admin Governance (`frontend/src/`):** Effective permission provider (`GET /auth/me/permissions`), `PermissionGate`, accessible `<Forbidden />` route, role-consistent navigation/route guards, and `AdminAuthorizationPanel` inside `AdminDashboard` with EN/TA/SI translations.

---

## 2. Increment Plan (`Tasks 001–031`)

| Task | Branch | Scope & Seed Mapping |
| --- | --- | --- |
| `001` | `feat/005-001-baseline-preflight` | R10 post-merge check (`c5db3191`), codebase RBAC/IDOR reconciliation, Master Plan, Execution Manifest, Baseline Report (`Seed 102`) |
| `002` | `feat/005-002-authz-threat-model` | Authorization STRIDE threat model & IDOR/escalation attack matrix (`Seed 103`) |
| `003` | `feat/005-003-authz-architecture-adr` | `ADR-012` (Policy Engine), `ADR-013` (Legacy Role / `BUSINESS` / `admin_role` Reconciliation), `ADR-014` (Tenant-Readiness `ScopeType`) (`Seed 084, 104`) |
| `004` | `feat/005-004-permission-and-resource-taxonomy` | Pure `PermissionAction`, `ResourceType`, `Permission` identifiers & canonical serialization (`Seed 001–003`) |
| `005` | `feat/005-005-role-definitions-and-catalog` | Versioned `RoleCatalog` (`CLIENT`, `BUSINESS`, `WORKER`, `ADMIN`, `SUPER_ADMIN`, `SUPPORT_ADMIN`, `VERIFICATION_ADMIN`) & legacy normalization (`Seed 004, 008, 017–020`) |
| `006` | `feat/005-006-scope-type-and-tenant-readiness` | Explicit `ScopeType` (`PLATFORM`, `ORGANIZATION`, `SELF`, `RESOURCE`), `GrantScope`, fail-closed `TenantContext`, anti-client-scope guard (`Seed 005, 077–082`) |
| `007` | `feat/005-007-relationship-and-ownership-model` | Pure `ResourceFacts` ownership/participant/review predicates & suspended checks (`Seed 007, 043–050`) |
| `008` | `feat/005-008-policy-evaluation-engine` | Deny-by-default `AuthorizationPolicyEngine`, deny precedence, suspended blocking, RFC-9457 error mapping (`Seed 006, 009–015, 022`) |
| `009` | `feat/005-009-authz-repository-contracts` | Typed `RoleGrantRepository`, `AuthorizationAuditRepository`, `PolicyVersionRepository` protocols & `RoleGrantEntity` (`Seed 025, 027, 031`) |
| `010` | `feat/005-010-policy-cache-and-audit-domain` | `AuthzAuditEvent` redaction/provenance domain model & versioned policy cache invalidation (`Seed 016, 060–065`) |
| `011` | `feat/005-011-bootstrap-and-grant-safety` | Pure grant validation: prevent self-escalation, self-modification, and last active `SUPER_ADMIN` lock (`Seed 021, 056–058`) |
| `012` | `feat/005-012-mongo-authz-indexes` | Additive MongoDB indexes for `authz_role_grants`, `authz_audit_logs`, and `authz_policy_meta` (`Seed 026, 028`) |
| `013` | `feat/005-013-mongo-grant-repository` | `MongoRoleGrantRepository` atomic grants/revocations, effective-date windows, explicit deny queries (`Seed 026–030`) |
| `014` | `feat/005-014-mongo-authz-audit-repository` | `MongoAuthzAuditRepository` + correlation/redaction audit helper & scope-sensitive read (`Seed 060–066, 110`) |
| `015` | `feat/005-015-principal-resolver-and-grant-seed` | `PrincipalAuthorizationResolver`, cache-version checking, idempotent `seed_initial_grants` (`Seed 009, 011–012, 020, 032`) |
| `016` | `feat/005-016-authz-backfill-migration` | Dry-run & execute `migrations/authz_grant_backfill.py` + rollback safety (`Seed 023–024, 106`) |
| `017` | `feat/005-017-authz-di-providers` | DI providers (`get_policy_principal`, `require_permission`, `require_any_permission`) preserving legacy compatibility (`Seed 033–034`) |
| `018` | `feat/005-018-authz-policy-metadata-and-admin-apis` | `GET /auth/me/permissions` (& `/api/v1/auth/me/permissions`) + `/admin/authz/*` catalog, grants, audit & `require_recent_auth` (`Seed 051–055, 059, 066, 068`) |
| `019` | `feat/005-019-identity-and-profile-authz` | Centralized authorization on `user_routes.py` & `IdentityProfileService` (incl. `BUSINESS` dashboard parity) (`Seed 035–036, 043`) |
| `020` | `feat/005-020-client-and-worker-route-authz` | Policy enforcement across `client_routes.py` & `worker_routes.py` + closing `POST /worker/jobs/{id}/dispute` IDOR (`Seed 017–018, 037, 044–046`) |
| `021` | `feat/005-021-task-lifecycle-and-invoice-authz` | Ownership & policy enforcement across `task_routes.py` + closing `GET /tasks/{id}/invoice` IDOR (`Seed 037, 045–046, 086, 089`) |
| `022` | `feat/005-022-applications-reviews-and-chat-authz` | Policy enforcement on `application_routes.py`, `review_routes.py`, `chat_routes.py`, `notification_routes.py` & `TaskApplicationService` (`Seed 038–039, 048, 088`) |
| `023` | `feat/005-023-private-file-and-ml-authz` | Centralized policy on `/uploads/*`, `ai_routes.py` (`/ai/trust-score/{id}`, `/ai/worker-recommendations`, `/ai/emergency-match`) & `recommendation_routes.py` (`Seed 040–041, 047, 091`) |
| `024` | `feat/005-024-admin-subrole-and-escalation-hardening` | Enforce granular `admin_role` policies across `admin_routes.py` & `/health/diagnostics`, blocking sub-admin escalation & last-admin lock (`Seed 019, 021, 042, 050, 057–059, 090`) |
| `025` | `feat/005-025-frontend-permission-state` | React `permissionHelpers.js`, `AuthContext` permission sync + stale grant refresh, EN/TA/SI translations & tests (`Seed 068, 073, 114`) |
| `026` | `feat/005-026-frontend-route-guards-and-forbidden` | `<Forbidden />` page, `PermissionGate`, `App.jsx` (`BUSINESS` & permission guards), `Navbar.jsx` filtering (`Seed 069–072, 075–076, 113`) |
| `027` | `feat/005-027-frontend-admin-grant-management` | `AdminAuthorizationPanel.jsx` integrated in `AdminDashboard` for role catalog, grant/revoke & audit view (`Seed 070–071, 074`) |
| `028` | `feat/005-028-role-action-idor-regression-matrix` | Complete Role × Action matrix, IDOR, `/api/v1` parity, suspended principal & concurrency race tests (`Seed 083, 085–093, 108–109`) |
| `029` | `feat/005-029-policy-inventory-drift-and-contract` | Route policy coverage & drift-detection architecture gate + OpenAPI contract tests (`Seed 094–095, 101, 105`) |
| `030` | `feat/005-030-e2e-authorization-workflows` | Playwright Chromium E2E RBAC, `BUSINESS` journey, `<Forbidden />`, spoofed 403 & admin grant workflows (`Seed 099, 115`) |
| `031` | `feat/005-031-final-assurance-and-docs` | Bootstrap/rollback/audit runbooks (`Seed 067, 096–098, 100`), full verification, `FEAT_005_*` closure docs & cross-cutting `docs/*` alignment (`Seed 102–118`) |
