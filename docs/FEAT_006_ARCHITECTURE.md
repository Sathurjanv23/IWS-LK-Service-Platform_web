# FEAT-006 Architecture Specification — Multi-Tenant Organization Foundation

**Status:** In Progress (`Tasks 001–038`)  
**ADRs:** [ADR-014](./architecture/adr/ADR-014-tenant-scope-and-fail-closed-boundaries.md), [ADR-015](./architecture/adr/ADR-015-multi-tenant-data-ownership.md), [ADR-016](./architecture/adr/ADR-016-future-postgresql-extraction-criteria.md), [ADR-017](./architecture/adr/ADR-017-tenant-context-and-rollback-policy.md)  
**Threat Model:** [FEAT_006_THREAT_MODEL.md](./FEAT_006_THREAT_MODEL.md)

---

## 1. Bounded Context & Clean Architecture Module Layout

```text
backend/app/
  modules/
    organizations/                # Pure domain, rules, contracts & use cases (ZERO FastAPI/PyMongo imports)
      domain.py                   # OrganizationEntity, OrganizationType, OrganizationStatus, slug & lifecycle invariants
      entitlements.py             # OrganizationSettings, TenantEntitlement, seat count, UsageMeterSnapshot (no billing), export policy
      membership.py               # MemberRole, MemberStatus, OrganizationMemberEntity, transfer/leave/last-owner rules
      invitations.py              # OrganizationInviteEntity, HMAC-SHA256 tokens, TTL, resend caps, InviteDeliveryPort
      audit.py                    # OrgAuditEvent, OrgAuditEventType, actor & scope PII/secret redaction
      repositories.py             # Protocol ports (Org, Membership, Settings, Invitation, Audit) & bounded pagination types
      services.py                 # Lifecycle, Membership, Invitation, Switch & Settings application services
      presentation.py             # Organization router DI builders & v1-compatible response mappers
    authorization/
      catalog.py                  # Extended with tenant org:* permissions and TenantRolePolicy mapping
  infrastructure/
    database/
      mongo.py                    # Additive unique/compound/TTL/sparse organization_id indexes
      repositories/
        mongo_org_repository.py   # MongoDB organization, settings, membership, invitation, audit adapters + atomic CAS locks
    security/
      tenant_proof.py             # MongoTenantProofProvider implementing authorization/scope.py:TenantProofProvider
  bootstrap/
    providers.py                  # Request-scoped get_tenant_context / require_org_permission DI providers
  routes/ & api/v1/
    organization_routes.py        # Mounted on root & /api/v1 for full OpenAPI & legacy parity
    admin_routes.py               # Platform admin org oversight & explicit audited X-Support-Reason inspection
    task_routes.py / file_routes  # Scoped by optional verified organization_id while preserving personal mode
frontend/src/
  utils/
    organizationHelpers.js        # Pure role, lifecycle, invite-token scrubbing & switcher helpers (node:test covered)
    translations.js               # EN / TA / SI trilingual keys for organizations, members, invites & settings
  services/
    api.js                        # Organization API calls + fail-safe X-Organization-Id active workspace header propagation
  context/
    AuthContext.jsx               # Active workspace state (Personal Mode vs verified Organization) synced cleanly
  components/organizations/
    OrganizationSwitcher.jsx      # Navbar workspace selector with keyboard navigation & suspended indicators
    MemberTable.jsx               # Paginated members list, role selector, owner transfer & last-owner guardrails
    InviteMemberModal.jsx         # Role-scoped email invitation issue modal & validation
  pages/
    Organizations.jsx             # User organization list, create organization form, suspended notices
    OrganizationWorkspace.jsx     # Tabs for members, pending invitations, settings, entitlements, export & audit summary
    AcceptOrganizationInvite.jsx  # Token-scrubbed JSON accept/reject flow supporting multi-org same-email invitees
```

---

## 2. Canonical Request & Data Flow

1. **Authentication (`get_current_user`):** Existing JWT + `auth_sessions` verification identifies the user and their platform role/sub-role.
2. **Tenant Context Resolution (`get_tenant_context`):**
   - No `X-Organization-Id` header / omitted workspace -> Personal Mode (`organization_id=None`), preserving all legacy `CLIENT`/`BUSINESS`/`WORKER`/`ADMIN` behavior.
   - Supplied `X-Organization-Id` -> `MongoTenantProofProvider` validates both `organizations` record existence/lifecycle and active membership in `organization_members`. Non-members, removed/suspended members, or unknown IDs fail closed (`403`).
3. **Intra-Tenant & Resource Authorization:**
   - Every `/organizations*` and `/api/v1/organizations*` endpoint binds an explicit FastAPI authorization dependency (`test_authz_policy_coverage.py`).
   - Tenant mutations fail closed when `organization.status` is `SUSPENDED`, `ARCHIVED`, or `DELETION_PENDING` (except explicit reactivation/platform oversight).
   - Operational `tasks`, `applications`, and private `files` filter and tag writes cleanly with `organization_id` when invoked in a verified org context while never exposing `organization_id=None` personal records across tenants.
4. **Commercial Readiness Without Billing Side Effects:** `TenantEntitlement`, live active+pending seat counts, `UsageMeterSnapshot`, and `OrganizationExportSummary` enforce structural contracts and zero financial side-effects ahead of `FEAT-014`.
