# FEAT-005 Authorization Operations Runbook

**Scope:** MongoDB authorization grant bootstrap/backfill, non-destructive rollback, administrative grant governance, step-up MFA troubleshooting, and audit log correlation (`app/modules/authorization/`, `backend/scripts/migrate_authz_grants.py`, `AdminAuthorizationPanel.jsx`).

---

## 1. Initial Grant Backfill & Idempotent Seeding

The additive `authz_role_grants`, `authz_audit_logs`, and `authz_policy_meta` collections preserve existing `users.role` and `users.admin_role` compatibility while enabling persistent role grants and overrides.

1. **Preview Planned Seed Changes (Dry-Run & Unknown Role Check):**
   ```bash
   cd backend
   python -m scripts.migrate_authz_grants --dry-run --strict-unknown
   ```
   - Prints JSON summary containing `action`, `scanned_users`, `created_grants`, `already_present`, `skipped_inactive`, `skipped_unknown_role`, `policy_version_after`, `dry_run`, and `indexes_verified`.
   - `--strict-unknown` exits with code `2` if any active user carries an unrecognized legacy role string so administrators can remediate account metadata prior to backfill.
2. **Apply Idempotent Seed Backfill:**
   ```bash
   cd backend
   python -m scripts.migrate_authz_grants --actor-id "ops:initial-backfill"
   ```
   - Ensures all `MongoDatabaseManager` / `ensure_indexes(db)` constraints exist (`grant_id` unique, sparse unique `active_grant_key`, compound TTL / audit indexes).
   - Creates `source="seed_backfill"` platform grants safely while preserving pre-existing `source="admin_grant"` records untouched and skipping `Suspended` / `Disabled` accounts.

---

## 2. Non-Destructive Backfill Rollback

If an authorization seed rollout must be reverted without removing manual administrative grants or losing historical audit records:

1. **Preview Seed Rollback:**
   ```bash
   cd backend
   python -m scripts.migrate_authz_grants --rollback --dry-run
   ```
2. **Execute Targeted Seed Rollback:**
   ```bash
   cd backend
   python -m scripts.migrate_authz_grants --rollback --actor-id "ops:rollback-incident"
   ```
   - Revokes **only** active `source="seed_backfill"` grants (`revoked_at` timestamp + `revocation_reason` recorded).
   - Leaves manual `source="admin_grant"` entries intact.
   - Bumps `authz_policy_meta.version` monotonically so every active API worker's `PrincipalAuthorizationResolver` invalidates cached permission snapshots immediately.
3. **Verify Health & Smoke Baseline:**
   ```bash
   python3 scripts/smoke-check.py --backend-url http://127.0.0.1:8000 --frontend-url http://127.0.0.1:5173
   ```

---

## 3. Administrative Grant Governance & Safety Invariants

1. **Who Can Grant/Revoke Policies:** Only `SUPER_ADMIN` (`Permission.AUTHZ_POLICY_GRANT`, `Permission.AUTHZ_POLICY_REVOKE`) can mutate grants via `/admin/authz/grants` or the `AdminDashboard` -> **Access Governance** panel. `ADMIN` holds read-only audit/inspection access; `SUPPORT_ADMIN` and `VERIFICATION_ADMIN` have zero policy-management permissions.
2. **Protected Safety Rules (Enforced Server-Side in `grant_rules.py` & `authz_routes.py`):**
   - **No Self-Modification / Self-Escalation:** An administrator cannot create or revoke grants targeting their own `user_id`, nor grant roles/permissions exceeding their own privilege rank.
   - **Last `SUPER_ADMIN` Lock:** Revoking a `SUPER_ADMIN` role grant or issuing a blocking `deny` grant / suspension that would leave zero active `SUPER_ADMIN` principals fails closed with `409 Conflict` / `403 Forbidden`.
   - **Step-Up Authentication (`require_recent_auth`):** Mutating `/admin/authz/grants` (`POST` / `DELETE`) and `/admin/admins/*` requires an interactive sign-in within the last **15 minutes**; stale tokens receive `403` and surface the step-up prompt banner in `AdminAuthorizationPanel.jsx`.
   - **Explicit `DENY` Precedence & Immediate Revocation:** Any active `effect="deny"` rule overrides any `ALLOW` grant at the same or broader scope, and `Suspended` / `Disabled` users bypass cached positive roles cleanly.

---

## 4. Audit Monitoring & Troubleshooting

1. **Query Authorization Audit Feed:**
   - API: `GET /admin/authz/audit` (`?decision_outcome=deny|mutation|allow&limit=40`) — redacts secret keys/JWTs in metadata automatically.
   - UI: `AdminDashboard` -> **Access Governance** -> **Authorization Audit Feed** (scoped by role: non-governance admins cannot view grant mutation logs).
2. **Common Failure Triage:**
   - **Unexpected `403 Forbidden`:** Inspect user effective state via `GET /admin/authz/users/{user_id}` or `Inspect Access` in UI to check `account_status`, active `DENY` grants, or expired `expires_at` windows.
   - **Stale UI Permissions After Grant:** Click **Refresh** in Governance panel or reload `/auth/me/permissions`; cross-tab `BroadcastChannel` (`auth_channel`) synchronizes bumped `policyVersion` across open browser tabs automatically.
   - **`422 Unprocessable Entity` on Automated Grant API Calls:** Ensure enum values match canonical lowercase backend contracts (`"effect": "allow" | "deny"`, `"scope_type": "platform" | "organization" | "self" | "resource"`).
   - **Unverified Tenant Organization Requests (`FEAT-006` Boundary):** `ScopeType.ORGANIZATION` always fails closed unless a trusted server-side `TenantProofProvider` verifies membership; client-supplied org headers or IDs are rejected.
