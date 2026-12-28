# FEAT-006 Pull Request & Safe Manual Merge Manifest

**Starting Verified `origin/main` SHA:** `598249ed8bd9dac7412636d27bc426f3f0cdbb97` (`PR #204`, merged `2026-12-26T03:27:10Z`)  
**Current Verified `origin/main` SHA:** `fffa1f8be32494e80c14e734f19ba3baa15ff7c9` (`PR #244`, merged `2026-12-28T09:39:54Z`)  
**Workflow Policy Applied:** Every implementation PR targets `main`; strictly sequential stacked branch ancestry (`001 -> 038`); same-PR CI failure recovery only (`#245` corrective commits cleanly appended); zero automatic merges or closes.

---

## Remaining Open FEAT-006 PRs — Required Manual Merge Sequence

Increments **`Tasks 001–036` (`PR #205`–`#244`, excluding Dependabot `#230`–`#233`)** are **ALREADY MERGED** into `origin/main` (`fffa1f8`). Only **`PR #245` (`Task 037`)** and this **Task `038` closure PR** remain open for manual merge into `main`:

| Merge Order | PR # | Branch | Target | Head SHA | CI Status | Scope Summary |
|---|---|---|---|---|---|---|
| **1 (`Task 037`)** | **`#245`** ([link](https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web/pull/245)) | `feat/006-037-e2e-multi-tenant-workflows` | `main` | `1f81a4d` | **`6/6 PASS`** (`52268877291`, `52268877152`, `52268877330`) | Playwright Chromium E2E multi-tenant workflow & cross-tenant isolation suite + `authSeed.py` `issue-org-invite` |
| **2 (`Task 038`)** | **Pending PR publish (created from `feat/006-038-final-assurance-and-docs`)** | `feat/006-038-final-assurance-and-docs` | `main` | Committed on `feat/006-038-final-assurance-and-docs` | Run automatically on PR publish (verify **`6/6 PASS`**) | `TENANT_ISOLATION_RUNBOOK.md`, `FEAT_006_*` implementation/security/verification/PR manifests, and synchronized architecture/DB/API/security/roadmap/test status docs |

> **Gate Before `FEAT-007`:** Wait for **`6/6 PASS`** on the Task `038` PR, manually merge **`#245` -> Task `038`**, then verify `origin/main` CI green before beginning **FEAT-007**.

---

## Complete Merged FEAT-006 Implementation PR History (`PR #205` – `PR #244`)

| Range | PRs Merged | Head SHA Range | Merged Scope Summary |
|---|---|---|---|
| `Tasks 001–003` | `#205` – `#207` | `d865689` .. `ffea626` | Preflight, `VERIFICATION_ADMIN` UI gating fix, Multi-Tenant Threat Model (`TENANT-THR-01..10`), `ADR-015..017`, `FEAT_006_ARCHITECTURE.md` |
| `Tasks 004–010` | `#208` – `#214` | `404a8e7` .. `61a2579` | Pure `organizations/` bounded context (`domain`, `entitlements`, `membership`, `invitations`, `rbac`, `repositories`, `audit`) + domain unit tests |
| `Tasks 011–017` | `#215` – `#221` | `788e942` .. `8e40049` | MongoDB tenant/operational indexes, all 6 Mongo repos, `SmtpInviteDeliveryAdapter`, `migrate_org_tenants.py` dry-run/rollback, `MongoTenantProofProvider` |
| `Tasks 018–022` | `#222` – `#226` | `46deab1` .. `bb58597` | `OrganizationSwitchService`, `org_providers.py`, `OrganizationLifecycleService`, `MembershipManagementService`, `InvitationWorkflowService`, `OrganizationSettingsService` |
| `Tasks 023–029` | `#227` – `#229`, `#234` – `#237` | `6740199` .. `bf12980` | `/organizations*` CRUD/switch/settings/export/lifecycle/members/invitations routes, tenant-scoped tasks/apps/private files, `/admin/organizations*` oversight + BOLA/race security matrix |
| `Tasks 030–036` | `#238` – `#244` | `d6de2be` .. `5742635` | `organizationHelpers.js`, `X-Organization-Id` HTTP header client, `OrganizationSwitcher`, `Organizations`, `OrganizationWorkspace`, `MemberTable`, `InviteMemberModal`, `OrgInvitationsPanel`, `/accept-org-invite`, `OrganizationSettingsPanel`, `OrgAuditLogPanel`, `AdminOrganizationsPanel`, task visibility/badges, `/health/diagnostics` & OpenAPI parity contracts |
