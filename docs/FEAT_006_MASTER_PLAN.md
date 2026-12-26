# IWS.LK — FEAT-006 Master Plan: Multi-Tenant Organization Foundation

## 1. Overview & Baseline Verified State

- **Feature:** `FEAT-006` — Multi-Tenant Organization Foundation
- **Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`
- **Verified `origin/main` Baseline SHA:** `598249ed8bd9dac7412636d27bc426f3f0cdbb97` (Merge of `PR #204`, `FEAT-005 Task 031`)
- **Predecessor CI Verification on `origin/main` (`598249e`):**
  - `IWS.LK DevSecOps Security Pipeline` run `51890343909`: `success`
  - `IWS.LK CI/CD Pipeline` run `51890343939`: `success`
  - `IWS.LK Container & DAST Pipeline` run `51890343961`: `success`
- **Open Pull Requests at Feature Start:** `0`
- **Explicit Out-of-Scope Boundaries:**
  - `FEAT-007` worker evidence, credential verification, and trust workflows.
  - Commercial subscriptions, invoices, or payment capture side-effects (`FEAT-014` / `FEAT-022`).
  - Destructive database rewrites or mandatory migration of legacy personal accounts (`CLIENT`, `BUSINESS`, `WORKER`, `ADMIN`).

## 2. Pre-Implementation Codebase Reconciliation

| Capability Area | Baseline Status | Repository Evidence |
|---|---|---|
| Tenant scope value objects & proof port | `VERIFIED_IMPLEMENTED` (hook only) | `backend/app/modules/authorization/scope.py` (`ScopeType`, `GrantScope`, `TenantContext`, `TenantProofProvider`, `assert_tenant_access_ready`); `docs/architecture/adr/ADR-014-tenant-scope-and-fail-closed-boundaries.md` |
| Sub-role admin UI isolation (`VERIFICATION_ADMIN`) | `PARTIAL` (fixed in Task 001) | `frontend/src/pages/AdminDashboard.jsx` included `PERMISSIONS.AUDIT_LOG_READ` in `canViewGovernance`; remediated via `canAccessAuthzGovernancePanel(permissionSnapshot)` in Task `001` |
| `organizations` domain, membership, invitations, settings, audit | `NOT_IMPLEMENTED` | `backend/app/modules/` currently contains only `administration`, `authorization`, `identity`, `jobs`, `marketplace`, `notifications`, `trust`, `workers` |
| MongoDB multi-tenant collections, indexes & repositories | `NOT_IMPLEMENTED` | `backend/app/infrastructure/database/mongo.py` has no `organizations`, `organization_members`, `organization_invitations`, `organization_settings`, or `organization_audit_logs` indexes |
| Request `TenantContext` extraction & `/organizations*` routes | `NOT_IMPLEMENTED` | No `/organizations` or `/api/v1/organizations` endpoints registered |
| Tenant-scoped `tasks`, `applications`, `files` isolation | `NOT_IMPLEMENTED` | Existing task, application, and private file queries do not filter by verified `organization_id` |
| Frontend organization workspaces, switcher & invites UI | `NOT_IMPLEMENTED` | No organization switcher, workspace UI, or EN/TA/SI organization translation keys |

## 3. Architectural, Security, and Workflow Guardrails

1. **GitHub Workflow:** One dedicated branch (`feat/006-NNN-...`), one focused initial commit, and one PR targeting `main` per task. Branch strictly from the preceding verified GREEN pushed head. Never advance until all 6 CI checks (`Backend CI (FastAPI & Pytest)`, `Frontend CI (React, Vite & Lint)`, `E2E Browser Tests (Playwright)`, `Secret Scanning Gate`, `SCA Dependency Security Gate`, `Container Build & Runtime Gate`) pass on the exact pushed SHA. Same-PR recovery only for CI failures. Never auto-merge, close, or force-push.
2. **Clean Architecture Boundaries:** `backend/app/modules/organizations/` domain, policies, and repository protocols MUST NOT import `fastapi`, `starlette`, `pymongo`, `bson`, `app.infrastructure`, `app.api`, `app.routes`, or `app.database` (`backend/tests/architecture/test_architecture_rules.py`).
3. **Default-Deny Authorization & API Parity:** Every new endpoint must declare an explicit policy dependency (`backend/tests/architecture/test_authz_policy_coverage.py`) and mirror root paths in `/api/v1` (`backend/tests/contract/test_authz_openapi_contracts.py`).
4. **Fail-Closed Tenant Derivation:** Active organization context is derived ONLY from server-side active membership via `TenantProofProvider`. Spoofed headers, guessed IDs, inactive memberships, or suspended organizations for mutation operations fail closed (`403`). Omitted organization context preserves legacy personal mode (`CLIENT`, `BUSINESS`, `WORKER`, `ADMIN`).
5. **Security Blockers & Governance:** Preserve `SEC-001` production deployment block until owner confirms Google OAuth secret rotation. Preserve unapproved status of existing scanner exceptions unless explicitly owner-approved.

## 4. Sequential 38-Task Increment Plan (`001–038`, Covering All 121 Seeds)

| Task | Branch | Focus & Deliverables | Mapped Seeds |
|---|---|---|---|
| `001` | `feat/006-001-baseline-preflight` | FEAT-005 post-merge verification, `VERIFICATION_ADMIN` `canAccessAuthzGovernancePanel` UI fix, Master Plan, Execution Manifest, Baseline Report | `105, 121` |
| `002` | `feat/006-002-multi-tenant-threat-model` | `docs/FEAT_006_THREAT_MODEL.md` (`TENANT-THR-01..10`) + `docs/THREAT_MODEL.md` update | `106` |
| `003` | `feat/006-003-tenant-architecture-and-adrs` | `ADR-015` (Data Ownership), `ADR-016` (Future PostgreSQL Criteria), `ADR-017` (Tenant Context & Rollback), `docs/FEAT_006_ARCHITECTURE.md` | `102, 103, 104, 107` |
| `004` | `feat/006-004-org-domain-model` | `organizations/domain.py` (`OrganizationEntity`, slug normalization/reserved slugs, legal/display names, types, lifecycle states & invariants) + unit tests | `001, 002, 003, 004, 005, 008` |
| `005` | `feat/006-005-org-settings-and-entitlements` | `organizations/entitlements.py` (`OrganizationSettings`, `TenantEntitlement`, seat count, `UsageMeterSnapshot` with zero billing side-effects, export policy contract) + unit tests | `007, 097, 098, 099, 100, 101` |
| `006` | `feat/006-006-org-membership-domain` | `organizations/membership.py` (`MemberRole`, `MemberStatus`, `OrganizationMemberEntity`, join validation, owner transfer, removal, leave, last-owner protection) + unit tests | `006, 017, 018, 019, 020, 021, 022, 023, 024, 025` |
| `007` | `feat/006-007-org-invitation-domain` | `organizations/invitations.py` (`OrganizationInviteEntity`, CSPRNG token + HMAC-SHA256 hash, expiry, resend caps, accept/reject/revoke, duplicate rules, `InviteDeliveryPort`) + unit tests | `026, 027, 028, 029, 030, 031, 032, 033, 034` |
| `008` | `feat/006-008-org-rbac-catalog` | Tenant permissions in `authorization/catalog.py` & `TenantRolePolicy` matrix + negative cross-tenant permission tests | `043, 044, 045, 046, 047, 048, 049, 050, 051, 111` |
| `009` | `feat/006-009-org-repository-protocols` | `organizations/repositories.py` protocols (org, membership, settings, invitation, audit, bounded pagination, orphan checks) + unit contract tests | `009, 010, 011, 012, 014, 068, 115` |
| `010` | `feat/006-010-org-audit-domain` | `organizations/audit.py` (`OrgAuditEventType` for creation/membership/invite/switch/lifecycle, strict actor & scope redaction) + unit tests | `080, 081, 082, 083, 084, 113` |
| `011` | `feat/006-011-org-mongo-indexes` | Additive MongoDB unique/compound/TTL/sparse `organization_id` indexes in `mongo.py` + integration index tests | `013, 061, 066` |
| `012` | `feat/006-012-mongo-organization-repository` | `MongoOrganizationRepository` & settings persistence with optimistic concurrency + integration tests | `009, 011, 014, 052, 054, 055, 056, 057` |
| `013` | `feat/006-013-mongo-membership-repository` | `MongoMembershipRepository` with atomic owner transfer & last-owner guard + Mongo concurrency tests | `010, 017, 018, 019, 020, 022, 023, 024, 025, 092, 112` |
| `014` | `feat/006-014-mongo-invitation-repository` | `MongoInvitationRepository` with sparse pending uniqueness, atomic accept/reject/revoke & resend counters + concurrency tests | `026, 027, 028, 029, 030, 031, 032, 033, 091, 112` |
| `015` | `feat/006-015-mongo-org-audit-repository` | `MongoOrgAuditRepository` (tenant-isolated reads, bounded queries, redacted writes) + integration tests | `080, 081, 082, 083, 084, 094, 113` |
| `016` | `feat/006-016-tenant-migration-and-seed` | Idempotent org seeder + `backend/scripts/migrate_org_tenants.py` (`--dry-run`, `--execute`, `--rollback`, `--strict-orphan`) preserving personal records + tests | `015, 016, 062, 067, 068, 104, 109` |
| `017` | `feat/006-017-mongo-tenant-proof-provider` | `MongoTenantProofProvider` implementing `TenantProofProvider` (`authorization/scope.py`) + unit/integration tests | `035, 037, 042, 090, 093` |
| `018` | `feat/006-018-tenant-context-dependency` | FastAPI tenant request dependency (`X-Organization-Id` / session switch claim -> verified `TenantContext`, fail-closed `403`, personal fallback) + `OrganizationSwitchService` + tests | `035, 036, 037, 038, 039, 040, 041, 042, 083, 093, 110` |
| `019` | `feat/006-019-org-lifecycle-service` | `OrganizationLifecycleService` (`create`, `suspend`, `reactivate`, `archive`, `deletion_request` blocking active workflows, safe retention) + tests | `052, 053, 054, 055, 056, 057, 059, 060` |
| `020` | `feat/006-020-membership-management-service` | `MembershipManagementService` (paginated list, role changes, atomic owner transfer, removal, leave, last-owner enforcement) + tests | `021, 022, 023, 024, 025, 046, 048, 049, 058` |
| `021` | `feat/006-021-invitation-workflow-service` | `InvitationWorkflowService` (issue, resend, accept across multi-org same email, reject, revoke) + delivery adapter & tests | `026, 027, 028, 029, 030, 031, 032, 033, 034, 047, 089, 091` |
| `022` | `feat/006-022-org-settings-and-metering-service` | `OrganizationSettingsService` (settings update, live seat count, `UsageMeterSnapshot`, data export summary policy) + tests | `007, 011, 044, 045, 051, 097, 098, 099, 100, 101` |
| `023` | `feat/006-023-org-crud-and-switch-routes` | `/organizations`, `/organizations/{org_id}`, `/settings`, `/export-summary`, `/switch` (+ `/api/v1` parity) with DI & authz coverage tests | `036, 040, 041, 042, 043, 044, 045, 052, 053, 101, 108, 115` |
| `024` | `feat/006-024-org-lifecycle-and-audit-routes` | `/organizations/{org_id}/suspend`, `/reactivate`, `/archive`, `/deletion-request`, `/entitlements`, `/audit-logs` (+ `/api/v1`) + tests | `051, 054, 055, 056, 057, 059, 060, 080, 084, 085, 094, 097, 098, 099, 100` |
| `025` | `feat/006-025-org-membership-routes` | `/organizations/{org_id}/members`, `/members/{member_id}/role`, `/transfer-ownership`, `/members/{member_id}`, `/leave` (+ `/api/v1`) + tests | `022, 023, 024, 025, 046, 048, 049, 058, 081` |
| `026` | `feat/006-026-org-invitation-routes` | `/organizations/{org_id}/invitations`, `/resend`, `/revoke`, `/invitations/accept`, `/reject`, `/mine` (+ `/api/v1`) + tests | `026, 027, 028, 029, 030, 031, 032, 033, 034, 047, 082, 089, 091` |
| `027` | `feat/006-027-tenant-scoped-tasks-and-files` | Optional verified `organization_id` scoping for `tasks`, `applications`, and private `files` while preserving legacy personal records + tests | `012, 061, 062, 063, 064, 065` |
| `028` | `feat/006-028-platform-admin-tenant-oversight` | Platform admin oversight `/admin/organizations*` + explicit support-access reason header/audit + lifecycle metrics + tests | `039, 085, 087, 095` |
| `029` | `feat/006-029-tenant-isolation-security-suite` | Multi-tenant fixture factory, invalid tenant spoofing matrix, BOLA cross-tenant negative suite, audit isolation, timeout/fallback & race tests | `050, 069, 088, 089, 090, 091, 092, 093, 094, 095, 111, 112, 113, 114` |
| `030` | `feat/006-030-frontend-org-helpers-and-i18n` | `organizationHelpers.js`, `api.js` org client & `X-Organization-Id` context header, `AuthContext` workspace state, EN/TA/SI `translations.js` + `node:test` | `072, 078, 079, 114, 117` |
| `031` | `feat/006-031-frontend-tenant-switcher-and-org-list` | `OrganizationSwitcher.jsx` & `Organizations.jsx` (list, create form, suspended state banner, keyboard/a11y) + unit tests | `070, 071, 072, 078, 116` |
| `032` | `feat/006-032-frontend-org-workspace-and-members` | `OrganizationWorkspace.jsx` & `MemberTable.jsx` (members table, role edit, owner transfer, leave/remove guardrails) + unit tests | `073, 076, 116` |
| `033` | `feat/006-033-frontend-org-invitations-ui` | `InviteMemberModal.jsx`, pending invite management, `/accept-org-invite` safe token handling & accept/reject UI + unit tests | `074, 075` |
| `034` | `feat/006-034-frontend-org-settings-and-lifecycle` | Organization Settings, entitlement seat summary & usage meter UI, data export summary, suspend/reactivate/archive/deletion UI + unit tests | `077, 078, 097, 098, 099, 100, 101` |
| `035` | `feat/006-035-frontend-admin-org-oversight-ui` | `AdminDashboard.jsx` platform organization oversight tab + tenant badge integration in workspace task UI + unit tests | `079, 085, 087, 117` |
| `036` | `feat/006-036-org-openapi-contracts-and-diagnostics` | `test_org_openapi_contracts.py` (`/organizations*` `/api/v1` parity & policy drift) + `/health/diagnostics` org readiness & count checks | `068, 108, 115, 119` |
| `037` | `feat/006-037-e2e-multi-tenant-workflows` | `e2e/tests/org-tenant-workflows.spec.mjs` Chromium E2E covering create, switch, invite, accept, role edit, cross-tenant `403`, personal mode | `096, 118` |
| `038` | `feat/006-038-final-assurance-and-docs` | `docs/devsecops/TENANT_ISOLATION_RUNBOOK.md`, dependency/container check, `FEAT_006_*` closure docs, cross-cutting doc updates, final CI gate | `086, 120, 121` |
