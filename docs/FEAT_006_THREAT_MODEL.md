# FEAT-006 Multi-Tenant Organization Security Threat Model

**Baseline Revision:** `598249ed8bd9dac7412636d27bc426f3f0cdbb97` (`origin/main`) -> `d865689` (`PR #205`, Task `001`)  
**Methodology:** STRIDE + OWASP API Security Top 10 (`API1` BOLA, `API3` BOPLA, `API5` BFLA) + OWASP ASVS Multi-Tenancy Access Control  
**Scope:** Organization domain (`organizations/`), membership & ownership lifecycle, HMAC-hashed invitations, server-derived `TenantContext`, scoped `tasks`/`applications`/`files`, platform admin support-access oversight, organization audit logs, and React workspace/switcher flows.

---

## 1. Multi-Tenant Trust Boundaries & Protected Assets

### 1.1 Trust Boundaries
1. **TB-T1 Browser Client / `X-Organization-Id` Header -> FastAPI Tenant Context Layer:** Client-supplied `X-Organization-Id`, query filters, URL route parameters (`{org_id}`), localStorage workspace state, and UI role badges are strictly **untrusted**. Tenant membership proof MUST come from `MongoTenantProofProvider` querying live active membership and active organization records.
2. **TB-T2 Personal Account Scope vs. Organization Tenant Scope:** Users operate either in **Personal Mode** (`organization_id = None`, legacy `CLIENT`/`BUSINESS`/`WORKER`/`ADMIN`) or within a **Verified Organization Context** (`TenantContext.verified(...)`). No shared query may accidentally blend `organization_id: None` personal records into tenant workspaces or vice versa.
3. **TB-T3 Intra-Tenant Role Boundaries vs. Platform Governance:** Organization roles (`owner`, `admin`, `member`, `viewer`) are scoped strictly to that organization and NEVER confer platform-wide `ADMIN`/`SUPER_ADMIN` privileges. Conversely, platform admin oversight routes MUST declare explicit `ScopeType.PLATFORM` permissions and log explicit support-access metadata.
4. **TB-T4 Invitation Token Channel -> Identity Linking:** Invitation secrets sent out-of-band MUST be hashed with HMAC-SHA256 at rest, passed in POST JSON request bodies (never query strings), and matched atomically to a single verified recipient email or authenticated session.

### 1.2 Protected Assets
- Organization records (`organizations`: identity, normalized `slug`, `type`, `status`, owner metadata, retention window).
- Tenant memberships & bindings (`organization_members`: `role`, `status`, `user_id`, `organization_id`).
- Invitation secrets (`organization_invitations`: `token_hash`, `invited_email`, `expires_at`, `resend_count`).
- Tenant-scoped business entities (`tasks`, `applications`, `files` with optional `organization_id`).
- Organization settings, entitlement snapshots, read-only usage meters, and redacted audit events (`organization_audit_logs`).

---

## 2. Multi-Tenant STRIDE Threat Register & Mitigations

| Threat ID | STRIDE / OWASP | Threat Vector & Failure Mode | Required Control (Mapped Task) | Verification Target |
|---|---|---|---|---|
| **TENANT-THR-01** | Spoofing / `API1` | Client sends a spoofed or guessed `X-Organization-Id` header or path `{org_id}` for an organization they do not belong to (or where membership is `suspended`/`removed`). | Derive `TenantContext` solely via `MongoTenantProofProvider` checking active org + active member in DB; fail closed with `403` and audit denial (`Tasks 017, 018, 029`). | `test_org_tenant_context_security.py`, `test_org_isolation_matrix.py` |
| **TENANT-THR-02** | Information Disclosure / `API1` BOLA | Cross-tenant read, mutation, file download, or data export by swapping `task_id`, `application_id`, `file_id`, or `{org_id}` across organizations. | Enforce `TenantContext` filter on all tenant-scoped repositories and fail-closed `ResourceFacts` ownership checks on `/tasks`, `/applications`, `/uploads`, and `/organizations` (`Tasks 023–027, 029`). | `test_org_isolation_matrix.py`, `test_org_routes.py` |
| **TENANT-THR-03** | Credential Disclosure & Replay / `API2` | Plaintext invitation tokens leaked from DB dump, URL query logs, or replayed concurrently across two simultaneous accept requests. | Generate CSPRNG invite tokens, store HMAC-SHA256 digests (`OTP_PEPPER` / server key) with TTL & resend caps, accept/reject via JSON POST body only, and use atomic CAS `pending -> accepted` transition (`Tasks 007, 014, 021, 026`). | `test_mongo_invitation_concurrency.py`, `test_org_invitation_workflows.py` |
| **TENANT-THR-04** | Identity Confusion / Multi-Org Leak | Same email address invited to Org A and Org B triggers wrong-tenant acceptance, duplicate membership crash, or leaked pending invites for other emails. | Key uniqueness by `(organization_id, normalized_email, status='pending')`, list `mine` strictly filtered to verified user email, and require explicit org-scoped acceptance (`Tasks 014, 021, 026, 029`). | `test_org_invitation_workflows.py`, `test_org_isolation_matrix.py` |
| **TENANT-THR-05** | Denial of Governance / Concurrency Race | Simultaneous `remove`, `leave`, or role-downgrade requests eliminate the last `owner`, leaving an organization permanently unmanageable. | Enforce atomic single/last-owner invariant in both domain logic and MongoDB conditional updates (`Tasks 006, 013, 020, 025, 029`). | `test_mongo_membership_concurrency.py`, `test_org_isolation_matrix.py` |
| **TENANT-THR-06** | Tampering / Lifecycle Bypass | Mutating settings, inviting members, creating tasks, or deleting an organization while `SUSPENDED`/`ARCHIVED` or while active open/assigned tasks exist. | Lifecycle transition matrix in `OrganizationEntity`, active workflow blocker prior to deletion request, and fail-closed write guard when org != `ACTIVE` (`Tasks 004, 019, 024, 027`). | `test_org_domain.py`, `test_org_lifecycle_routes.py` |
| **TENANT-THR-07** | Legacy Data Corruption / Regression | Migrating multi-tenant schemas breaks existing personal `CLIENT`/`BUSINESS`/`WORKER` accounts, mixes personal tasks into org views, or breaks non-org routes. | Additive nullable/sparse `organization_id` fields, non-destructive `migrate_org_tenants.py --dry-run` / `--rollback`, and explicit `organization_id=None` preservation (`Tasks 011, 016, 018, 027, 029`). | `test_org_migration_dry_run.py`, `test_org_personal_compatibility.py` |
| **TENANT-THR-08** | Elevation of Privilege / `API5` BFLA | Organization `viewer` or `member` invokes admin-only invite/settings/role endpoints, or org `owner` targets platform `/admin/*` endpoints. | Explicit `TenantRolePolicy` checks bound to FastAPI route dependencies + separation from platform `AdminSubRole` (`Tasks 008, 023–026, 028`). | `test_org_rbac_catalog.py`, `test_org_isolation_matrix.py` |
| **TENANT-THR-09** | Repudiation & Over-Privileged Support Access | Platform administrators browse tenant workspaces silently without justification or audit trail, or tamper with tenant data under a spoofed org header. | Platform admin oversight routes (`Tasks 028, 035`) require `ScopeType.PLATFORM` permissions, explicit `X-Support-Reason` validation for tenant inspection, and immutable audit events (`Seed 087`). | `test_admin_org_oversight.py` |
| **TENANT-THR-10** | Information Disclosure in Logs & UI | Invite tokens, raw emails, bearer tokens, or internal tenant keys appear in `organization_audit_logs`, error payloads, or React query/localStorage leaks. | Apply actor/scope redaction on all `OrgAuditEvent` persistence, fragment/memory invite token extraction with `history.replaceState` scrubbing, and RFC-9457 error handling (`Tasks 010, 015, 030, 033`). | `test_org_audit_domain.py`, `test_mongo_org_audit_repository.py` |

---

## 3. Out-of-Scope & Compensating Boundaries for `FEAT-006`

- Commercial payment processing, Stripe/gateway webhooks, and invoice mutations (`TENANT` entitlement counters are strictly read-only metering contracts with zero billing side-effects).
- `SEC-001` Google OAuth secret rotation remains an owner action blocking production deployment outside this threat model.
