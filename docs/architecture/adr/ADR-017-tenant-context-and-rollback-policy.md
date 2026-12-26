# ADR-017: Server-Derived Tenant Context Resolution and Safe Rollback Policy

- **Status:** Proposed (`FEAT-006`, Seed `104`)
- **Context:** Clients will pass workspace selection hints (e.g., `X-Organization-Id` or `/organizations/switch`), yet client headers and cookies can never be trusted to prove organization membership. Additionally, FEAT-006 schema additions must support safe non-destructive dry-run and rollback in case staging/production deployment must revert.
- **Decision:**
  1. **Server-Derived `TenantContext` (`ADR-014` Continuation):**
     - `MongoTenantProofProvider` implements `app.modules.authorization.scope.TenantProofProvider`.
     - If no organization header/switch target is supplied, the request executes in personal mode (`TenantContext` absent / `organization_id=None`).
     - If `X-Organization-Id` is supplied, the server queries live `organizations` and `organization_members` (`status == active`) before yielding `TenantContext.verified(...)`. Suspended/archived/missing organizations or non-member principals fail closed (`403`) immediately.
     - Explicit platform oversight (`ScopeType.PLATFORM` admins) requires valid `ADMIN`/`SUPER_ADMIN`/`SUPPORT_ADMIN` authorization, an explicit `X-Support-Reason`, and immutable support-access audit logging.
  2. **Safe Rollback Policy:**
     - `backend/scripts/migrate_org_tenants.py` supports `--dry-run`, `--execute`, `--rollback`, and `--strict-orphan`.
     - Because `organization_id` fields on `tasks`, `applications`, `files`, and `auth_sessions` are purely additive and optional, rollback reverses backfill tags or drops only FEAT-006 additive backfill markers without touching user accounts, personal passwords, or pre-existing task records.
     - Intermediate PRs keep uncompleted tenant endpoints unreachable or fail-closed until full authorization and isolation tests pass.
- **Consequences:** Zero ambiguous tenant state, clean fallback for legacy users, and safe rollback without data loss.
