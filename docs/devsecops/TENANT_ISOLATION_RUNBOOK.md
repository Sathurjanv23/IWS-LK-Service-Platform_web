# FEAT-006 Tenant Isolation & Multi-Tenant Operations Runbook

**Scope:** Multi-tenant MongoDB indexes, non-destructive tenant migration/orphan inspection (`backend/scripts/migrate_org_tenants.py`), fail-closed `TenantContext` verification, organization lifecycle troubleshooting, and audited platform support access (`app/modules/organizations/`, `AdminOrganizationsPanel.jsx`, `/health/diagnostics`).

---

## 1. Index Verification, Orphan Detection & Non-Destructive Tenant Migration

All multi-tenant collections (`organizations`, `organization_settings`, `organization_members`, `organization_invitations`, `organization_audit_logs`) and additive sparse operational indexes on `tasks.organization_id`, `applications.organization_id`, `files.organization_id`, and `auth_sessions.active_organization_id` preserve Personal Mode (`organization_id = None`) compatibility without breaking legacy queries.

1. **Preview Migration & Strict Orphan Audit (Dry-Run):**
   ```bash
   cd backend
   python -m scripts.migrate_org_tenants --dry-run --strict-orphan
   ```
   - Inspects `tasks`, `applications`, and `files` with missing/null `organization_id` vs. orphaned `organization_id` values lacking a matching `organizations` record.
   - `--strict-orphan` exits non-zero when dangling invalid `organization_id` references are detected so operators can reconcile data before rollout.
2. **Apply Idempotent Multi-Tenant Index & Default Workspace Migration:**
   ```bash
   cd backend
   python -m scripts.migrate_org_tenants --actor-id "ops:tenant-bootstrap"
   ```
3. **Non-Destructive Rollback of Seeded Tenant Artifacts:**
   ```bash
   cd backend
   python -m scripts.migrate_org_tenants --rollback --dry-run
   python -m scripts.migrate_org_tenants --rollback --actor-id "ops:tenant-rollback"
   ```
   - Reverts only script-seeded records without deleting live user-created organizations or tenant audit trails.

---

## 2. Fail-Closed Tenant Proof & Spoofing Triage

- **Runtime Derivation (`MongoTenantProofProvider`):** Active organization context is derived strictly by validating both the organization document (`status == "active"` for standard mutations, or `!= "archived"` on read-only workspace inspection where allowed) and an active membership row (`status == "active"`) in `organization_members`.
- **Untrusted Inputs:** Client-supplied `X-Organization-Id`, URL `{org_id}`, and browser `localStorage` workspace values NEVER grant tenant access independently.
  - Spoofed `X-Organization-Id` on `/tasks`, `/client`, `/applications`, `/user`, or `/uploads/private` fails closed with `HTTP 403` (`tenant_unverified` / `organization_archived`).
  - Omitting `X-Organization-Id` keeps callers strictly in Personal Mode (`organization_id = None`), never mixing organization-private (`visibility = "organization_only"`) tenant items into unrelated personal views.

---

## 3. Organization Lifecycle & Last-Owner Safety

1. **Last-Owner Protection:** Removing or downgrading the sole active `owner` in `organization_members` fails atomically in both domain logic (`membership.py`) and Mongo conditional updates (`MongoMembershipRepository`) with `409 Conflict` / `400`. Voluntary `/organizations/{org_id}/leave` requires prior `POST /organizations/{org_id}/transfer-ownership`.
2. **Workflow Blockers Before Closure:** `POST /organizations/{org_id}/archive` and `POST /organizations/{org_id}/deletion-request` block closure when active/open tasks remain within the tenant workspace.
3. **Suspended / Deletion-Pending Workspaces:** Read-only settings/entitlements/audit inspection remain accessible to authorized members; mutating organization invites/tasks fails closed; `ARCHIVED` tenants reject standard member access with `403` (`organization_archived`).

---

## 4. Platform Admin Oversight & Redacted Diagnostics

1. **Audited Support Inspection (`X-Support-Reason`):** `GET /admin/organizations/{org_id}` (and UI **AdminDashboard -> Organizations -> Inspect**) requires a non-empty `X-Support-Reason` header (`>= 8` chars) and persists a redacted `SUPPORT_ACCESS_GRANTED` event in `organization_audit_logs`.
2. **Health Diagnostics (`GET /health/diagnostics`):** Returns non-secret `"multi_tenant"` counts (`total_organizations`, `active_organizations`, `active_memberships`, `orphan_summary`) strictly behind `Permission.SYSTEM_DIAGNOSTIC_READ` without exposing secrets or PII.
3. **No Live Billing Side-Effects:** `TenantEntitlement` and `UsageMeterSnapshot` counters are read-only telemetry ahead of `FEAT-014` / `FEAT-022` (`billing_side_effects_enabled = false`).
