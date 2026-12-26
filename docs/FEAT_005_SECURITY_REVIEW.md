# FEAT-005 Security Review — Enterprise Authorization & Permission Controls

**Review Scope:** `Tasks 001–031` (`PR #174–#203` merged in `main` @ `09bc3b2` + Task `031` docs/runbooks PR)  
**Production Deployment Recommendation:** **HOLD PRODUCTION DEPLOYMENT** until the repository owner confirms `SEC-001` Google OAuth secret rotation and signs off on `CVE-2026-137940` (`PENDING_OWNER_APPROVAL`).

---

## 1. Authorization Security Controls Implemented & Verified

| Finding / Threat | Risk & Root Cause Before FEAT-005 | Implemented FEAT-005 Control | Automated Verification Evidence | Status |
| --- | --- | --- | --- | --- |
| Invoice IDOR (`AUTHZ-THR-01`) | `GET /tasks/{task_id}/invoice` required only `get_current_user`, exposing client/worker invoice details to strangers | Enforced `Permission.INVOICE_READ` + `RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT` across stored & fallback invoices | `test_task_lifecycle_and_invoice_authz.py`, `test_authz_matrix_and_idor.py` | **RESOLVED** (`PR #194`, `#201`) |
| Job Dispute IDOR (`AUTHZ-THR-02`) | `POST /worker/jobs/{task_id}/dispute` lacked task participant checks, allowing strangers to mark tasks `DISPUTED` | Enforced `Permission.DISPUTE_CREATE` + `RelationshipPredicate.ASSIGNED_WORKER` (or authorized admin) | `test_client_and_worker_route_authz.py`, `test_authz_matrix_and_idor.py` | **RESOLVED** (`PR #193`, `#201`) |
| Admin Sub-Role Escalation (`AUTHZ-THR-03`, `AUTHZ-THR-08`) | `admin_routes.py` used blanket `ADMIN_ONLY`; sub-admins could invite admins, edit roles/statuses, or read security events | Enforced granular `VERIFICATION_ADMIN`/`SUPPORT_ADMIN`/`ADMIN`/`SUPER_ADMIN` mappings, `SUPER_ADMIN`-only mutations, `require_recent_auth`, self-modification lock, and last-`SUPER_ADMIN` protection | `test_admin_subrole_and_escalation_authz.py`, `test_authz_grant_safety.py`, `test_authz_admin_api.py` | **RESOLVED** (`PR #184`, `#191`, `#197`) |
| Trust-Score Exposure (`AUTHZ-THR-06`) | `GET /ai/trust-score/{user_id}` exposed breakdowns to any logged-in user | Enforced `Permission.AI_INSIGHT_READ` + `RelationshipPredicate.ADMIN_OR_SELF` | `test_file_and_ml_authz.py`, `test_authz_matrix_and_idor.py` | **RESOLVED** (`PR #196`, `#201`) |
| Multi-Tenant Scope Spoofing (`AUTHZ-THR-04`) | No fail-closed scope boundary prior to `FEAT-006` | `ScopeType` + `TenantContext` fail closed unless verified by server-side `TenantProofProvider` | `test_authz_scope_and_tenant_readiness.py` | **RESOLVED (Ready for `FEAT-006`)** |
| Route Drift & Legacy Role Leakage (`AUTHZ-THR-07`) | `BUSINESS` blocked on `/client/*` & `/tasks`; dual `/api/v1` + legacy routes lacked policy coverage gate | AST scan confirms zero `require_roles(...)` calls in routes/services; recursive OpenAPI route walker asserts every non-allowlisted endpoint carries explicit policy dependencies | `test_authz_policy_coverage.py`, `test_authz_openapi_contracts.py` | **RESOLVED** (`PR #202`) |
| Stale Cache & Concurrent Duplicate Grants (`AUTHZ-THR-05`) | Static role tokens/caches or race conditions could grant duplicates or stale permissions | Sparse unique `active_grant_key` index (`DuplicateResourceError`), monotonic `policy_version` cache invalidation, instant `Suspended`/`Disabled` bypass | `test_mongo_authz_grant_repository.py`, `test_principal_authorization_resolver.py`, `test_authz_matrix_and_idor.py` | **RESOLVED** (`PR #185`–`#188`, `#201`) |
| UI Grant Contract & State Preservation (`AUTHZ-THR-09`) | Frontend sent uppercase `ALLOW`/`PLATFORM` (triggering `422`) and unmounted `AdminDashboard` spinner on `policyVersion` refresh | Normalized lowercase enum serialization (`allow`/`platform`), preserved grant confirmation banners via `hasLoadedRef`, added `<Forbidden />` UI & E2E verification | `permissionHelpers.test.mjs`, `authz-rbac-workflows.spec.mjs` (`11/11` E2E passing) | **RESOLVED** (`PR #198`–`#200`, `#203`) |

---

## 2. Preserved Security Blockers & Exceptions (Unchanged / Non-Bypassed)

1. **`SEC-001` (Critical Production Blocker):** Plaintext credentials remain purged from tracked files, but owner rotation of the pre-PR#2 Google OAuth secret in Google Cloud Console remains unconfirmed (`deploy-staging.yml` and `release.yml` remain blocked).
2. **`CVE-2026-137940` (`pillow==13.0.0`, Time-Bound Exception):** Active until `2027-03-31` in `docs/devsecops/security-exceptions.json` with status `PENDING_OWNER_APPROVAL` (`fix_versions=[]`; mitigated by `PIL.ImageMath` non-usage and `JPEG`/`PNG`/`WEBP` decoder allowlist).
3. **`ZAP 90003` Swagger UI `/docs` SRI Note:** Remains documented as the single Backend Medium DAST finding for future release hardening (`FEAT-003` / `FEAT-025`).
