# FEAT-006 Security Review — Multi-Tenant Isolation & Governance Controls

**Review Scope:** `Tasks 001–038` (`PR #205–#244` merged into `main` @ `fffa1f8`; `PR #245` verified `6/6 PASS`; Task `038` closure PR)  
**Production Deployment Recommendation:** **HOLD PRODUCTION DEPLOYMENT** until owner confirms `SEC-001` Google OAuth secret rotation and signs off on `CVE-2026-137940` (`PENDING_OWNER_APPROVAL`).

---

## 1. Threat Remediation Verification (`TENANT-THR-01` – `TENANT-THR-10`)

| Threat ID | Risk Summary | Implemented FEAT-006 Control | Automated Evidence | Status |
| --- | --- | --- | --- | --- |
| `TENANT-THR-01` | Client spoofs `X-Organization-Id` or `{org_id}` path | `MongoTenantProofProvider` derives `TenantContext` strictly from server-side active membership + org state; fails closed with `403` | `test_mongo_tenant_proof.py`, `test_org_isolation_matrix.py`, `org-tenant-workflows.spec.mjs` | **VERIFIED** |
| `TENANT-THR-02` | Cross-tenant BOLA on tasks, applications, files, exports | `authorize_tenant_resource_creation`, `authorize_scoped_record_access`, and scoped filters on `task_routes`, `client_routes`, `application_routes`, `main.py` (`/uploads/private`) | `test_org_scoped_resources.py`, `test_org_isolation_matrix.py` | **VERIFIED** |
| `TENANT-THR-03` | Plaintext invite token leaks & concurrent double acceptance | CSPRNG tokens + HMAC-SHA256 hashes at rest (`token_hash`), JSON POST accept/reject, atomic CAS `pending -> accepted`, resend cooldown/caps | `test_mongo_invitation_repository.py`, `test_org_invitation_service.py`, `test_org_openapi_contracts.py` | **VERIFIED** |
| `TENANT-THR-04` | Multi-org invitation confusion or email spoofing | Sparse active `(organization_id, invited_email)` key; `/invitations/mine` & accept/reject bound to caller's verified account email | `test_org_invitation_routes.py`, `test_org_isolation_matrix.py` | **VERIFIED** |
| `TENANT-THR-05` | Concurrency race removing/downgrading last owner | Atomic owner-count invariant in `MembershipManagementService` and `MongoMembershipRepository` conditional updates | `test_mongo_membership_repository.py`, `test_org_isolation_matrix.py` | **VERIFIED** |
| `TENANT-THR-06` | Mutating suspended/archived orgs or deleting with active tasks | `OrganizationEntity` state machine, workflow blockers before archive/deletion, and `403` on archived tenant access | `test_org_lifecycle_service.py`, `test_org_lifecycle_and_audit_routes.py`, `test_org_isolation_matrix.py` | **VERIFIED** |
| `TENANT-THR-07` | Regressing Personal Mode (`CLIENT`/`BUSINESS`/`WORKER`) | Additive nullable `organization_id` fields, Personal Mode defaults (`organization_id = None`), dry-run/rollback migration CLI | `test_org_tenant_migration.py`, `test_org_scoped_resources.py` | **VERIFIED** |
| `TENANT-THR-08` | Intra-tenant privilege escalation or org-to-platform leakage | Tenant role permissions (`owner`/`admin`/`member`/`viewer`) isolated from platform `admin_role`s in `rbac.py` & `test_authz_policy_coverage.py` | `test_org_rbac_catalog.py`, `test_authz_policy_coverage.py` | **VERIFIED** |
| `TENANT-THR-09` | Unaudited platform admin access to tenant data | `/admin/organizations/{org_id}` enforces `Permission.ORGANIZATION_READ` (`ScopeType.PLATFORM`) + mandatory `X-Support-Reason` (`>= 8` chars) + `SUPPORT_ACCESS_GRANTED` audit | `test_admin_org_oversight.py` | **VERIFIED** |
| `TENANT-THR-10` | Secret/token/email leakage in audit logs or URL history | `redact_org_audit_metadata` strips tokens/secrets and masks emails; `/accept-org-invite` uses `#token=` fragment + immediate `history.replaceState` scrubbing; OpenAPI schemas verified free of secret/hash fields | `test_org_audit_domain.py`, `test_org_openapi_contracts.py`, `org-tenant-workflows.spec.mjs` | **VERIFIED** |

---

## 2. Preserved Governance & Scanner State

- **`SEC-001` (Production Deployment Blocker):** Pre-PR#2 exposed Google OAuth secret rotation by the repository owner in Google Cloud Console remains unconfirmed (`deploy-staging.yml` & `release.yml` remain gated).
- **`CVE-2026-137940` (`pillow==13.0.0`):** Active time-bound exception (`status: PENDING_OWNER_APPROVAL`, expires `2027-03-31`) in CI SCA gate remains preserved without bypassing.
- **No Live Billing Side-Effects:** Verified `billing_side_effects_enabled: False` and `billing_triggered: False` in `TenantEntitlement`, `UsageMeterSnapshot`, `OrganizationExportSummary`, and UI components.
