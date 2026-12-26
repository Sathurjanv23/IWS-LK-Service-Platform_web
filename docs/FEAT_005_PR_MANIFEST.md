# FEAT-005 Pull Request & Manual Merge Manifest

**Starting Verified `origin/main` SHA:** `c5db3191203e594347bfdcd9818e6f4b3b96a9da` (`PR #173`, merged `2026-12-25T09:20:10Z`)  
**Current Verified `origin/main` SHA:** `09bc3b22839562c6944dfae687285730f56e4927` (`PR #203`, merged `2026-12-26T03:15:36Z`)  
**Workflow Policy Applied:** Every PR targets `main`; sequential stacked branch ancestry; same-PR CI failure recovery; zero automatic merges or closes; owner manual merge control.

---

## Remaining Open PR — Final Manual Merge Required

All implementation increments **`PR #174` through `PR #203` (`Tasks 001–030`)** are **ALREADY MERGED** into `origin/main` (`09bc3b2`). Only this final closure documentation & operations runbook PR remains open for manual merge:

| Merge Order | PR # | Branch | Target Branch | Head SHA | CI Status | Mergeability | Scope Summary |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Final Safe Merge (`#31`)** | **Pending PR publish (created from this branch)** | `feat/005-031-final-assurance-and-docs` | `main` | Committed on `feat/005-031-final-assurance-and-docs` | Run automatically upon PR publish (must verify **6/6 PASS**) | Zero content diff against `09bc3b2` prior to Task `031` commit | Operational runbooks (`AUTHZ_OPERATIONS_RUNBOOK.md`), FEAT-005 implementation/security/verification/PR manifests, and synchronized `MASTER_PROJECT_STATUS.md`, `SECURITY_AUDIT.md`, `API_INVENTORY.md`, `CURRENT_PROJECT_AUDIT.md`, `TEST_COVERAGE_REPORT.md` |

> **Manual Merge Gate Before Starting FEAT-006:** After confirming all **6/6 CI checks pass** on the Task `031` PR, manually merge it into `main` so the repository status and runbooks land cleanly before beginning **FEAT-006 (Multi-Tenant Workspaces & Organizations)**.

---

## Complete Merged FEAT-005 PR History (`PR #174` – `PR #203`)

| Range | PRs Merged | Head SHA Range | Merged Scope Summary |
| --- | --- | --- | --- |
| `Tasks 001–003` | `#174` – `#176` | `9a57820` .. `f4b73a6` | Preflight & RBAC/IDOR audit reconciliation, Authorization Threat Model (`AUTHZ-THR-01..09`), `ADR-012`..`014` & `FEAT_005_ARCHITECTURE.md` |
| `Tasks 004–011` | `#177` – `#184` | `1d25bca` .. `b08d635` | Pure `app/modules/authorization/` domain (`Permission`, `RoleCatalog`, `BUSINESS` parity, `ScopeType`, `ResourceFacts`, deny-by-default `AuthorizationPolicyEngine`, repo contracts, `PolicyVersionedCache`, redacted `AuthzAuditEvent`, anti-escalation & last-`SUPER_ADMIN` `grant_rules`) |
| `Tasks 012–018` | `#185` – `#191` | `1a0ba95` .. `cbac10d` | Mongo indexes (sparse unique `active_grant_key`, TTL audit logs), `MongoRoleGrantRepository`, `MongoAuthzAuditRepository`, `PrincipalAuthorizationResolver`, idempotent backfill/rollback CLI (`scripts/migrate_authz_grants.py`), FastAPI DI providers & `/auth/me/permissions` + `/admin/authz/*` governance APIs |
| `Tasks 019–024` | `#192` – `#197` | `3dd91f5` .. `a2d70f4` | Full route & service migration (`user`, `client`, `worker`, `task`, `application`, `review`, `chat`, `notification`, `recommendation`, `ai`, `/uploads/*`, `admin`, `/health/diagnostics`), closing invoice/dispute/trust-score IDORs, `BUSINESS` parity, and `admin_role` sub-role segregation |
| `Tasks 025–027` | `#198` – `#200` | `6dd5439` .. `30a48fd` | React `permissionHelpers.js`, `AuthContext` `/auth/me/permissions` sync & `policyVersion` refresh, `<Forbidden />` UI, `<PermissionGate>`, `Navbar` filtering, EN/TA/SI translations, and `AdminAuthorizationPanel` inside `AdminDashboard` |
| `Tasks 028–030` | `#201` – `#203` | `6b3acb4` .. `a94f1e1` | Role×Action×Resource + 20 IDOR + race matrix, AST zero-`require_roles` + 100% route policy-coverage + OpenAPI v1 contract gates, Playwright Chromium RBAC & Admin Governance E2E workflows (including same-PR UI fixes for lowercase `allow`/`platform` serialization and non-unmounting `hasLoadedRef` refresh) |
