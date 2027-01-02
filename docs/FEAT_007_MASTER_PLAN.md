# IWS.LK — FEAT-007 Master Plan: Worker Profile & Verification

## 1. Overview & Baseline Verified State

- **Feature:** `FEAT-007` — Worker Profile & Verification
- **Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`
- **Verified `origin/main` Baseline SHA:** `5c751ea61e511a59af5a83abfcb7437b2209fe49` (Merge of `PR #246`, `FEAT-006 Task 038`; `73ef007` verified ancestor)
- **Predecessor CI Verification on `origin/main` (`5c751ea`):**
  - `IWS.LK CI/CD Pipeline` run `52271551122`: `success` (`Backend CI`, `Frontend CI`, `E2E Browser Tests (Playwright)`)
  - `IWS.LK DevSecOps Security Pipeline` run `52271551110`: `success` (`Secret Scanning Gate`, `SCA Dependency Security Gate`)
  - `IWS.LK Container & DAST Pipeline` run `52271551167`: `success` (`Container Build & Runtime Gate`)
- **Open Pull Requests at Feature Start:** `0`
- **Explicit Scope Limits:**
  - Marketplace ranking algorithms and ML trust intelligence belong to later features (`FEAT-008`, `FEAT-018`, `FEAT-020`).
  - No automated identity decision from unverified documents; human reviewer authorization (`VERIFICATION_ADMIN` / `ADMIN` / `SUPER_ADMIN`) with conflict-of-interest enforcement is required.
  - Preserve full backward compatibility with legacy worker accounts and existing `/worker/profile`, `/worker/skills`, `/worker/portfolio`, `/worker/certificates`, `/worker/availability` endpoints.

## 2. Pre-Implementation Codebase Reconciliation

| Capability Area | Baseline Status | Repository Evidence |
|---|---|---|
| Legacy worker self-profile, skills, portfolio, certificates, availability routes | `PARTIAL` | `backend/app/routes/worker_routes.py` stores flat fields directly on `users` without domain invariants, completeness scoring, public allowlist projection, qualification expiry, or private evidence workflow |
| `VERIFICATION_ADMIN` RBAC role & `WORKER_PROFILE_VERIFY` permission | `VERIFIED_IMPLEMENTED` (base only) | `backend/app/modules/authorization/catalog.py` assigns `WORKER_PROFILE_READ` and `WORKER_PROFILE_VERIFY` to `VERIFICATION_ADMIN`; dedicated evidence & verification permissions needed |
| `workers` Clean Architecture domain, policies & repository protocols | `NOT_IMPLEMENTED` | `backend/app/modules/workers/` contains only `presentation.py` compatibility export |
| Private verification evidence storage & malware-scan boundary | `NOT_IMPLEMENTED` | Only public profile photo upload exists (`user_routes.py`); no private evidence storage outside static directories, no malware scan boundary, no reviewer-scoped download |
| Verification request workflow, review queue, COI policy & audit history | `NOT_IMPLEMENTED` | No `worker_verification_requests`, `worker_evidence_files`, `worker_profile_reports`, or `worker_audit_logs` collections or admin review routes |
| Public worker profile allowlist projection & verification/expiry badges | `NOT_IMPLEMENTED` | No `/workers/{worker_id}/public-profile` endpoint or verified-vs-self-reported badge derivation |
| Frontend worker profile/verification center, public profile & admin review queue | `NOT_IMPLEMENTED` | Existing `Profile.jsx` / `WorkerDashboard.jsx` lack structured multilingual skills taxonomy, portfolio reorder/visibility, qualification expiry/renewal, private evidence submission, public preview, and admin verification queue |

## 3. Architectural, Security, and Workflow Guardrails

1. **GitHub Workflow:** One dedicated branch (`feat/007-NNN-...`), one focused initial commit, and one PR targeting `main` per task. Branch strictly from the preceding verified GREEN pushed head. Never advance until all 6 CI checks pass on the exact pushed SHA. Same-PR recovery only for CI failures. Never auto-merge, close, or force-push.
2. **Clean Architecture Boundaries:** `backend/app/modules/workers/` domain, policies, and repository protocols MUST NOT import `fastapi`, `starlette`, `pymongo`, `bson`, `app.infrastructure`, `app.api`, `app.routes`, or `app.database`.
3. **Default-Deny Authorization & API Parity:** Every new endpoint must declare an explicit policy dependency (`test_authz_policy_coverage.py`) and mirror root paths in `/api/v1`.
4. **Private Evidence & Trust Presentation:** Private verification evidence is never stored in public static directories and never exposed in public profile projections. Public profiles use an explicit field allowlist, distinguish verified claims from self-reported claims, reflect qualification expiry, and hide/redact suspended profiles.
5. **Security Blockers & Governance:** Preserve `SEC-001` production deployment block until owner confirms Google OAuth secret rotation. Preserve unapproved status of `CVE-2026-137940` (`pillow==13.0.0`). Never commit `docs/ai-prompts/` or temporary `sca-report.*` artifacts.

## 4. Sequential 38-Task Increment Plan (`001–038`, Covering All 120 Seeds)

| Task | Branch | Focus & Deliverables | Mapped Seeds |
|---|---|---|---|
| `001` | `feat/007-001-baseline-preflight` | FEAT-006 post-merge verification, `MASTER_PROJECT_STATUS.md` & `MASTER_ROADMAP.md` update, `FEAT_007_MASTER_PLAN.md`, `FEAT_007_BASELINE_REPORT.md`, `FEAT_007_EXECUTION_MANIFEST.md` | `104, 120` |
| `002` | `feat/007-002-worker-verification-threat-model` | `docs/FEAT_007_THREAT_MODEL.md` (`WORK-THR-01..12`) + `docs/THREAT_MODEL.md` update | `105` |
| `003` | `feat/007-003-worker-architecture-and-adrs` | `ADR-018` (Worker Profile & Verification Boundaries), `ADR-019` (Private Evidence & Malware Boundary), `ADR-020` (Badge & Expiry Policy), `docs/FEAT_007_ARCHITECTURE.md` | `106, 107, 108` |
| `004` | `feat/007-004-worker-profile-domain` | `workers/domain.py` (`WorkerProfileEntity`, contact visibility, language prefs, service location, lifecycle, completeness, anti-impersonation) + unit tests | `001–008, 073, 074` |
| `005` | `feat/007-005-worker-skills-domain` | `workers/skills.py` (multilingual EN/TA/SI Sri Lanka trade skill taxonomy, proficiency, experience validation, duplicate prevention, skill search) + unit tests | `009–015` |
| `006` | `feat/007-006-worker-portfolio-domain` | `workers/portfolio.py` (`PortfolioItemEntity`, metadata/description, ownership, visibility, reorder, caps, file linking) + unit tests | `017–025` |
| `007` | `feat/007-007-worker-qualifications-domain` | `workers/qualifications.py` (`QualificationType`, issuer, issue/expiry dates, verification state, supporting evidence, expiry & renewal rules) + unit tests | `026–033` |
| `008` | `feat/007-008-verification-workflow-domain` | `workers/verification.py` (`VerificationRequestEntity`, state machine, evidence completeness, reviewer assignment, COI self-review block, approve/reject/request-corrections/resubmit, history) + unit tests | `034–042, 088, 089, 094` |
| `009` | `feat/007-009-private-evidence-domain` | `workers/evidence.py` (`EvidenceClassification`, `EvidenceFileRecord`, content limits, `MalwareScannerPort`, retention, deletion safeguards, path-safety invariants) + unit tests | `043–051, 093` |
| `010` | `feat/007-010-availability-and-coverage-domain` | `workers/availability.py` (working location, service radius, remote eligibility, weekly schedule, `Asia/Colombo` timezone, visibility, public summary, `SchedulingAvailabilityPort`) + unit tests | `052–059` |
| `011` | `feat/007-011-trust-projection-and-reporting` | `workers/projection.py` (`PublicWorkerProfileProjection`, strict allowlist, verified vs self-reported badges, expiry badge, suspended redaction, `ProfileReportEntity`) + unit tests | `069–075, 096, 102` |
| `012` | `feat/007-012-worker-audit-and-repo-protocols` | `workers/audit.py` (redacted audit events), `workers/repositories.py` (protocols & bounded pagination), RBAC permissions in `authorization/catalog.py` + unit tests | `050, 068, 087, 090, 112` |
| `013` | `feat/007-013-worker-mongo-indexes` | Additive MongoDB indexes for `worker_profiles`, `worker_verification_requests`, `worker_evidence_files`, `worker_profile_reports`, `worker_audit_logs` + integration tests | `108` |
| `014` | `feat/007-014-mongo-worker-profile-repository` | `MongoWorkerProfileRepository` & codecs (profile, reports, paginated public directory, legacy `users` sync) + integration tests | `001–025, 052–068` |
| `015` | `feat/007-015-mongo-verification-repository` | `MongoVerificationRequestRepository` (atomic CAS review transitions, reviewer lock, duplicate active guard, queue filters & pagination) + concurrency tests | `034–042, 091, 094, 100, 101, 111` |
| `016` | `feat/007-016-mongo-evidence-and-audit-repositories` | `MongoWorkerEvidenceRepository` (retention, linked-request deletion lock) + `MongoWorkerAuditRepository` (redacted writes, bounded reads) + integration tests | `043–051, 090, 093, 112` |
| `017` | `feat/007-017-private-evidence-storage-and-scanner` | `LocalPrivateEvidenceStorage` (non-public path-safe storage, magic-byte validation, size cap) + `ConfigurableMalwareScannerAdapter` (fail-closed) + `core/settings.py` + tests | `043–046, 098, 109, 113` |
| `018` | `feat/007-018-worker-profile-migration-script` | `worker_profile_migration.py` & `backend/scripts/migrate_worker_profiles.py` (`--dry-run`, `--execute`, `--rollback`) preserving legacy `users` records + tests | `108` |
| `019` | `feat/007-019-worker-profile-service` | `WorkerProfileService` (self read/update, completeness, skills CRUD + taxonomy search, portfolio CRUD/reorder/visibility, availability update, legacy sync) + tests | `001–025, 052–064` |
| `020` | `feat/007-020-worker-qualification-service` | `WorkerQualificationService` (CRUD, renewal, expiry calculation, evidence links, validation constraints) + tests | `026–033, 099` |
| `021` | `feat/007-021-worker-evidence-service` | `WorkerEvidenceService` (authorized upload + malware scan, owner/reviewer protected download, audit, deletion safeguards) + tests | `043–051, 097, 098` |
| `022` | `feat/007-022-verification-workflow-service` | `VerificationWorkflowService` (draft, completeness, submit, duplicate guard, queue, assign, COI guard, approve/reject/request-corrections CAS, resubmit, notifications) + tests | `034–042, 087–094, 100, 101` |
| `023` | `feat/007-023-public-profile-and-report-service` | `PublicWorkerProfileService` (allowlist projection, badges, expiry, suspended redaction, report profile) + `bootstrap/worker_providers.py` DI wiring + tests | `066, 069–075, 096, 102` |
| `024` | `feat/007-024-worker-profile-and-skills-routes` | `schemas/worker_schema.py` + enhanced `/worker/profile`, `/worker/skills/taxonomy`, `/worker/skills*`, `/worker/availability` (+ `/api/v1`) + tests | `015, 016, 060, 061, 062, 107` |
| `025` | `feat/007-025-worker-portfolio-and-qualification-routes` | `/worker/portfolio*` (CRUD, upload, reorder, visibility) + `/worker/qualifications*` (CRUD, renew, expiry) (+ `/api/v1`) + tests | `021–033, 063, 064` |
| `026` | `feat/007-026-worker-evidence-and-verification-routes` | `/worker/evidence*` (upload, list, protected download, delete) + `/worker/verification*` (draft, submit, status, history, resubmit) (+ `/api/v1`) + tests | `034–051, 065` |
| `027` | `feat/007-027-public-worker-profile-and-report-routes` | `/workers/{worker_id}/public-profile`, `/workers/{worker_id}/report`, `/workers/directory` (+ `/api/v1`) + tests | `066, 068, 069–075, 114` |
| `028` | `feat/007-028-admin-verification-review-routes` | `/admin/verifications/*` (queue, detail, assign, approve, reject, request-corrections, protected evidence download, history) (+ `/api/v1`) + tests | `067, 087–094` |
| `029` | `feat/007-029-worker-verification-security-suite` | `tests/security/test_worker_verification_security.py` (ownership IDOR, public/private leak, cross-user evidence `403`, path abuse, expiry, duplicates, race, suspended, COI) | `095–102, 110, 111, 112` |
| `030` | `feat/007-030-frontend-worker-helpers-and-i18n` | `workerProfileHelpers.js`, `api.js` worker/verification/public/admin endpoints, EN/TA/SI `translations.js` + `node:test` | `086, 116` |
| `031` | `feat/007-031-frontend-worker-profile-and-skills-ui` | `WorkerProfileEditor.jsx`, `SkillSelectorPanel.jsx`, `AvailabilityCoveragePanel.jsx` + unit tests | `077, 078, 085` |
| `032` | `feat/007-032-frontend-qualifications-and-portfolio-ui` | `QualificationsPanel.jsx`, `PortfolioManagerPanel.jsx` + unit tests | `079, 080` |
| `033` | `feat/007-033-frontend-verification-tracker-and-evidence-ui` | `VerificationCenterPanel.jsx` (progress tracker, evidence upload, reviewer feedback, resubmit, history) + unit tests | `081, 082, 083` |
| `034` | `feat/007-034-frontend-public-worker-profile-ui` | `PublicWorkerProfile.jsx`, `/workers/:workerId`, public preview modal, report modal, `WorkerDashboard.jsx` / `Profile.jsx` integration + unit tests | `076, 084, 085, 115` |
| `035` | `feat/007-035-frontend-admin-verification-queue-ui` | `AdminVerificationQueuePanel.jsx` in `AdminDashboard.jsx` (queue filters, assign, protected evidence preview/download, private notes, decisions) + unit tests | `067, 087–092` |
| `036` | `feat/007-036-worker-openapi-contracts-and-diagnostics` | `test_worker_openapi_contracts.py` (`/api/v1` parity & policy drift) + `/health/diagnostics` worker verification & evidence storage checks | `107, 114, 118` |
| `037` | `feat/007-037-e2e-worker-verification-workflows` | `e2e/tests/worker-verification-workflows.spec.mjs` Playwright Chromium E2E (profile/skills/qual/evidence/submit -> admin request-corrections -> resubmit -> approve -> public badge & `403` evidence) | `103, 117` |
| `038` | `feat/007-038-final-assurance-and-docs` | `docs/devsecops/WORKER_VERIFICATION_RUNBOOK.md`, dependency/container check, `FEAT_007_*` closure docs, cross-cutting status updates, final CI gate | `119, 120` |
