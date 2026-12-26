# ADR-015: Multi-Tenant Data Ownership & Additive `organization_id` Model

- **Status:** Proposed (`FEAT-006`, Seed `102`)
- **Context:** IWS.LK must introduce multi-tenant business organizations, role-based memberships, and tenant-isolated tasks/applications/files without disrupting existing individual `CLIENT`, `BUSINESS`, `WORKER`, and `ADMIN` accounts or performing destructive database migrations on legacy records.
- **Decision:**
  1. **Shared MongoDB Cluster, Explicit Tenant Ownership Collections:**
     - Dedicated collections owned by the `organizations` bounded context: `organizations`, `organization_members`, `organization_invitations`, `organization_settings`, `organization_audit_logs`.
     - Existing shared operational collections (`tasks`, `applications`, `files`, `auth_sessions`) receive an **optional, nullable** `organization_id` field (`None` for legacy/personal mode).
  2. **Query & Write Isolation Rule:**
     - When executing in verified **Organization Context** (`TenantContext.verified`), all reads, counts, exports, and mutations include `{"organization_id": org_id}` and fail closed on cross-tenant document access (`403`).
     - When executing in **Personal Mode** (`organization_id is None`), legacy ownership queries match `{"$or": [{"organization_id": None}, {"organization_id": {"$exists": False}}]}` together with existing user ownership checks, ensuring personal resources never mix with tenant resources.
  3. **Additive Uniqueness Indexes:**
     - Normalized tenant `slug` unique on `organizations`.
     - `(organization_id, user_id)` unique on `organization_members`.
     - Sparse/partial active-pending invite uniqueness on `organization_invitations`.
     - Sparse `organization_id` secondary indexes on `tasks`, `applications`, `files`, and `auth_sessions`.
- **Alternatives Considered:**
  - Database-per-tenant provisioning: rejected due to operational connection-pool bloat on single-cluster deployment and premature DevOps complexity before bounded usage scaling.
  - Mandatory synthetic "personal org" migration for every existing user: rejected to avoid invasive breaking changes to existing API contracts and personal workflows (`Seed 062`, `Seed 093`).
- **Consequences:** Existing data stays readable cleanly without destructive rewrites, and bounded query scoping remains enforceable in CI and MongoDB integration tests.
