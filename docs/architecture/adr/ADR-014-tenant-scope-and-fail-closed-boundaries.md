# ADR-014: Explicit Scope Taxonomy and Fail-Closed Tenant Readiness Boundaries

- **Status:** Proposed (FEAT-005 Tasks `006`, `013`, `018`, `028`)
- **Context:** Multi-tenant organization memberships and tenant tables belong to **FEAT-006**, yet FEAT-005 authorization grants and policy evaluations must prepare explicit scope primitives without trusting client-supplied tenant headers or creating premature organization CRUD collections.
- **Decision:**
  1. **Explicit `ScopeType` Enum:** Every grant and evaluation binds cleanly to an explicit `ScopeType`:
     - `PLATFORM` (`scope_id="*"` platform-wide staff/marketplace capability)
     - `ORGANIZATION` (`scope_id=<org_id>` — strictly gated by server-verified tenant proof; fails closed in FEAT-005 whenever verified membership context is absent)
     - `SELF` (principal self-service actions tied to `principal.user_id`)
     - `RESOURCE` (`scope_id=<resource_id>` resource-scoped authorization / participant ownership)
  2. **Fail-Closed `TenantContext` Contract:** `TenantContext` carries optional server-verified `organization_id` (`verified_by_server: bool`). Client headers (`X-Organization-Id`, query args, request bodies) **never** establish `verified_by_server=True`. Evaluating any `ScopeType.ORGANIZATION` grant or request when `verified_by_server` is `False` raises `AuthorizationError` (`403`) unconditionally.
  3. **Compound Index Compatibility:** MongoDB `authz_role_grants` stores explicit `scope_type` and `scope_id` fields so `FEAT-006` adds verified `OrganizationMembershipRepository` adapters without breaking schema compatibility.
- **Alternatives Considered:**
  - Deferring `scope_type` until FEAT-006: rejected because un-scoped grants would require risky backfill migrations once multi-tenancy lands.
  - Implementing full organization membership endpoints inside FEAT-005: rejected as explicit FEAT-006 scope creep.
- **Consequences & Limitations:** Until FEAT-006 supplies verified organization memberships, all runtime production endpoints execute within `PLATFORM`, `SELF`, and `RESOURCE` scopes while `ORGANIZATION` evaluation remains tested cleanly via unit and security boundary tests.
- **Reversal Conditions:** `TenantProofProvider` protocol permits incremental attachment of `FEAT-006` membership repositories with zero changes to `AuthorizationPolicyEngine`.
