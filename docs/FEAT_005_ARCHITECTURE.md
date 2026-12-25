# FEAT-005 Architecture Specification — Authorization & Permission Management

**Status:** Proposed (`Tasks 004–031`)  
**ADRs:** [ADR-012](./architecture/adr/ADR-012-authorization-policy-engine.md), [ADR-013](./architecture/adr/ADR-013-legacy-role-and-admin-subrole-reconciliation.md), [ADR-014](./architecture/adr/ADR-014-tenant-scope-and-fail-closed-boundaries.md)

---

## 1. Layering & Package Ownership

```text
backend/app/
  modules/
    authorization/              # Pure domain, policy engine & contracts (NO FastAPI/PyMongo imports)
      domain.py                 # Permission, Action, ResourceType, RoleId, ScopeType, PolicyDecision
      catalog.py                # Versioned RoleCatalog & legacy role / admin_role normalization
      ownership.py              # ResourceFacts & pure owner/participant/reviewer/file predicates
      engine.py                 # Deny-by-default AuthorizationPolicyEngine & explicit deny precedence
      grant_rules.py            # Self-escalation, hierarchy & last-SUPER_ADMIN safety invariants
      audit_domain.py           # Redacted AuthzAuditEvent & PolicyCacheVersion value objects
      repositories.py           # Protocol interfaces (RoleGrantRepository, AuthorizationAuditRepository, PolicyVersionRepository)
      application.py            # GrantAdminService & PrincipalPermissionQuery use cases
  infrastructure/
    database/repositories/
      authz_grant_repository.py # MongoRoleGrantRepository (authz_role_grants, authz_policy_meta)
      authz_audit_repository.py # MongoAuthzAuditRepository (authz_audit_logs TTL + scoped read)
    security/
      authz_resolver.py         # PrincipalAuthorizationResolver + versioned snapshot cache & seed helpers
      authz_audit_logger.py     # Fail-safe redacted authorization audit helper
  bootstrap/
    providers.py                # FastAPI DI: get_policy_principal, require_permission, require_any_permission
  routes/ & api/v1/             # Shared policy enforcement + legacy compatibility + zero unguarded IDOR
frontend/src/
  context/
    permissionHelpers.js        # Effective permission matching helpers (pure JS, node:test covered)
    AuthContext.jsx             # Fetches & refreshes GET /auth/me/permissions cleanly with session state
  components/auth/
    PermissionGate.jsx          # UX gating helper with accessible disabled fallback
    AdminAuthorizationPanel.jsx # SUPER_ADMIN grant/revoke & authz audit viewer inside AdminDashboard
  pages/
    Forbidden.jsx               # Accessible EN/TA/SI 403 view returning user safely to dashboard
```

---

## 2. Canonical Decision Pipeline

1. **Authenticate (`get_current_user`):** Verifies JWT signature (`PyJWT`), `sid` session in `auth_sessions`, `tokens_valid_after`, and rejects `Suspended`/`Disabled` accounts (`403`).
2. **Resolve Principal (`PrincipalAuthorizationResolver`):** Builds `PolicyPrincipal` combining normalized account `role` (`CLIENT`/`BUSINESS`/`WORKER`/`ADMIN`), `admin_role` (`SUPER_ADMIN`/`ADMIN`/`SUPPORT_ADMIN`/`VERIFICATION_ADMIN`), and effective Mongo `authz_role_grants` (`ALLOW` / `DENY`, effective dates, unrevoked) keyed against `authz_policy_meta.version`.
3. **Evaluate Policy (`AuthorizationPolicyEngine`):**
   - Fail closed if principal is unauthenticated, `Suspended`, or `Disabled`.
   - Fail closed if `ScopeType.ORGANIZATION` lacks server-verified `TenantContext`.
   - Apply explicit matching `DENY` rules with strict precedence over any `ALLOW`.
   - Verify static permission grant (`resource:action`) plus required `ResourceFacts` relationship predicate where applicable (`task_owner`, `assigned_worker`, `task_participant`, `file_participant`, `self_only`, `admin_override`).
4. **Emit Redacted Audit Events:** Record grant/revoke mutations, admin escalations blocked, and sampled/explicit access denials in `authz_audit_logs` carrying `correlation_id` and masked identifiers.
