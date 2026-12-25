# ADR-013: Legacy Role Mapping, `BUSINESS` Parity, and Granular `admin_role` Enforcement

- **Status:** Proposed (FEAT-005 Tasks `005`–`024`)
- **Context:** Public registration (`Register.jsx`, `otp_auth_service.py`) supports `CLIENT`, `WORKER`, and `BUSINESS`, while `client_routes.py`, `task_routes.py`, `application_routes.py`, `user_routes.py`, `recommendation_routes.py`, `authStateHelpers.js`, and `App.jsx` accept only `CLIENT` (locking `BUSINESS` users out of dashboards and task creation). Simultaneously, all `/admin/*` endpoints use flat `require_roles(["ADMIN"])`, ignoring `users.admin_role` (`SUPER_ADMIN`, `ADMIN`, `SUPPORT_ADMIN`, `VERIFICATION_ADMIN`), enabling lower-privileged admins to invite admins or escalate roles.
- **Decision:**
  1. **Reconcile `BUSINESS` Accounts with Client Marketplace Capabilities:** Normalize legacy `BUSINESS` role to possess client marketplace permissions (`task:create`, `task:update_own`, `task:cancel_own`, `application:accept`, `invoice:read_own`, `review:submit_participant`, etc.) and reconcile `getDashboardPath`, `ProtectedRoute`, `/client/*`, `/tasks/*`, and `TaskApplicationService` cleanly without altering existing `role="BUSINESS"` database values.
  2. **Enforce Authoritative `admin_role` Mapping:** Preserve `users.role = "ADMIN"` for login/portal routing compatibility, while resolving distinct effective capabilities per `users.admin_role`:
     - `SUPER_ADMIN`: full platform & authorization grant governance (`/admin/invite`, `/admin/admins/{id}/role`, `/admin/authz/*`).
     - `ADMIN`: general marketplace moderation, user activation/suspension (`non-admin`), analytics & logs (no self/peer admin escalation or invite creation).
     - `SUPPORT_ADMIN`: dispute arbitration, user/task read inspection, and audit review (blocked from admin invites, role edits, and destructive system changes).
     - `VERIFICATION_ADMIN`: verification/identity/worker certificate review queue & user status inspection (blocked from admin escalation and task deletion).
  3. **Bootstrap & Last-`SUPER_ADMIN` Safety:** Legacy `users.role == "ADMIN"` accounts without an explicit `admin_role` default safely according to explicit migration policy; runtime role mutations prohibit self-escalation/self-demotion, require `require_recent_auth`, and block revoking/demoting the last active `SUPER_ADMIN`.
- **Alternatives Considered:**
  - Migrating all `BUSINESS` documents in `users` to `CLIENT`: rejected to avoid breaking distinct business analytics and upcoming FEAT-006 organization onboarding.
  - Continuing flat `ADMIN` role checks: rejected due to horizontal/vertical sub-admin privilege escalation risks.
- **Consequences & Limitations:** Existing `ADMIN` test fixtures expecting `admin_routes.py` governance endpoints must carry explicit `SUPER_ADMIN` or `admin_role` defaults matching migration rules.
- **Reversal Conditions:** Explicit mapping rules in `RoleCatalog` allow splitting `BUSINESS` or sub-admin permissions into tenant-specific catalogs cleanly during `FEAT-006`.
