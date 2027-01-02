# FEAT-007 Architecture Specification — Worker Profile & Verification

**Status:** In Progress (`Tasks 001–038`)  
**ADRs:** [ADR-018](./architecture/adr/ADR-018-worker-profile-and-verification-boundaries.md), [ADR-019](./architecture/adr/ADR-019-private-evidence-storage-and-malware-boundary.md), [ADR-020](./architecture/adr/ADR-020-verification-badge-and-expiry-policy.md)  
**Threat Model:** [FEAT_007_THREAT_MODEL.md](./FEAT_007_THREAT_MODEL.md)

---

## 1. Bounded Context & Clean Architecture Module Layout

```text
backend/app/
  modules/
    workers/                      # Pure domain, rules, contracts & use cases (ZERO FastAPI/PyMongo imports)
      domain.py                   # WorkerProfileEntity, ContactVisibility, ServiceLocation, completeness, anti-impersonation
      skills.py                   # Canonical EN/TA/SI Sri Lanka trade skill taxonomy, proficiency, experience & dedup rules
      portfolio.py                # PortfolioItemEntity, visibility (PUBLIC/PRIVATE), reorder & file linking invariants
      qualifications.py           # QualificationType, QualificationEntity, issuer, issue/expiry derivation & renewal rules
      verification.py             # VerificationRequestEntity state machine, completeness, COI guard, immutable history
      evidence.py                 # EvidenceClassification, EvidenceFileRecord, MalwareScannerPort, retention & delete locks
      availability.py             # Weekly schedule, service radius, remote eligibility, Asia/Colombo tz, SchedulingAvailabilityPort
      projection.py               # PublicWorkerProfileProjection strict allowlist, verified vs self-reported badges, ProfileReportEntity
      audit.py                    # WorkerAuditEvent, WorkerAuditEventType, strict PII/path redaction
      repositories.py             # Protocol ports (Profile, Verification, Evidence, Audit, Report) & bounded pagination
      profile_service.py          # WorkerProfileService (self read/update, skills, portfolio, availability, legacy sync)
      qualification_service.py    # WorkerQualificationService (CRUD, expiry, renewal, evidence links)
      evidence_service.py         # WorkerEvidenceService (upload + scan, protected download, deletion safeguards)
      verification_service.py     # VerificationWorkflowService (draft/submit/queue/assign/decide/resubmit/notifications)
      public_service.py           # PublicWorkerProfileService (allowlist projection, directory, profile reporting)
    authorization/
      catalog.py                  # Extended with worker evidence, verification submit/review & profile report permissions
  infrastructure/
    database/
      mongo.py                    # Additive indexes for worker_profiles, worker_verification_requests, worker_evidence_files, worker_profile_reports, worker_audit_logs
      migrations/
        worker_profile_migration.py # Idempotent dry-run/execute/rollback backfill from legacy users
      repositories/
        worker_codecs.py          # Dataclass <-> MongoDB document codecs
        worker_profile_repository.py
        worker_verification_repository.py # Atomic CAS transitions & active-request uniqueness
        worker_evidence_repository.py
        worker_audit_repository.py
    storage/
      private_evidence_storage.py # Confined non-public vault, magic-byte check, ConfigurableMalwareScannerAdapter
  bootstrap/
    worker_providers.py           # Explicit FastAPI DI providers for all worker services & storage adapters
  routes/ & api/v1/
    worker_routes.py              # Self profile, skills, taxonomy, portfolio, qualifications, evidence, verification, availability
    public_worker_routes.py       # /workers/{worker_id}/public-profile, /workers/{worker_id}/report, /workers/directory
    admin_routes.py               # /admin/verifications/* reviewer queue, assign, decisions, protected evidence download, history
frontend/src/
  utils/
    workerProfileHelpers.js       # Pure completeness, badge, expiry, file limit & review payload helpers (node:test)
    translations.js               # EN / TA / SI trilingual worker profile & verification strings
  services/
    api.js                        # Worker profile, skills, portfolio, qualifications, evidence, verification, public & admin APIs
  components/workers/
    WorkerProfileEditor.jsx       # Profile details, contact visibility, languages, service location & completeness bar
    SkillSelectorPanel.jsx        # Multilingual taxonomy search, proficiency & experience editor
    AvailabilityCoveragePanel.jsx # Working location, radius, remote eligibility, weekly schedule & timezone
    QualificationsPanel.jsx       # Trade certificates, issue/expiry badges, renewal & evidence linking
    PortfolioManagerPanel.jsx     # Safe image upload, reorder, public/private visibility & delete
    VerificationCenterPanel.jsx   # Progress tracker, private evidence upload, reviewer feedback, resubmit & history
  components/admin/
    AdminVerificationQueuePanel.jsx # VERIFICATION_ADMIN queue filters, assign, protected evidence download, private notes, decisions
  pages/
    PublicWorkerProfile.jsx       # Public allowlist view, verified vs self-reported badges, expiry, report modal, a11y
```

---

## 2. Canonical Request & Security Flow

1. **Worker Self-Service (`/worker/*` & `/api/v1/worker/*`):** Authenticated workers manage their profile, skills, portfolio, qualifications, availability, private evidence uploads, and verification drafts/submissions. Every mutation derives `worker_user_id` strictly from the verified session and strips server-owned verification flags.
2. **Private Evidence Pipeline:** Uploads validate extension, MIME, size cap, and magic bytes (`Pillow` restricted formats / `%PDF-`), pass through `MalwareScannerPort` (fail-closed), write to non-public UUID storage, record metadata in `worker_evidence_files`, and emit redacted audit entries.
3. **Human Verification Review (`/admin/verifications/*`):** Restricted to `VERIFICATION_ADMIN`, `ADMIN`, and `SUPER_ADMIN`. Enforces conflict-of-interest checks (`reviewer != worker`), atomic CAS state transitions, separation of `internal_reviewer_notes` from `worker_feedback`, and correction notifications.
4. **Public Trust Projection (`/workers/{worker_id}/public-profile`):** Projects strictly allowlisted fields, dynamically evaluates qualification expiry, separates verified vs self-reported claims, excludes private evidence/notes/masked contacts, and hides suspended accounts.
