# FEAT-007 Worker Profile & Verification Security Threat Model

**Baseline Revision:** `5c751ea61e511a59af5a83abfcb7437b2209fe49` (`origin/main`) -> `be1c94f` (`PR #247`, Task `001`)  
**Methodology:** STRIDE + OWASP API Security Top 10 (`API1` BOLA, `API3` BOPLA, `API4` Unrestricted Resource Consumption, `API5` BFLA) + OWASP File Upload Cheat Sheet  
**Scope:** Worker profile domain (`workers/`), multilingual skill taxonomy, portfolio uploads, qualification expiry/renewal, private verification evidence storage & malware-scan boundary, verification request state machine, human reviewer operations (`VERIFICATION_ADMIN`), conflict-of-interest enforcement, public allowlist projection, profile reporting, and audit logs.

---

## 1. Trust Boundaries & Protected Assets

### 1.1 Trust Boundaries
1. **TB-W1 Untrusted Worker Upload & Profile Input -> Validation & Storage Layer:** Worker-submitted display names, bios, portfolio images, qualification claims, and private verification documents (NIC/trade license/NVQ certificates) are strictly **untrusted**. Client-declared MIME types, filenames, verification flags, and badge values MUST NEVER be trusted server-side.
2. **TB-W2 Public Profile Surface vs. Private Evidence Vault:** Public worker profiles (`/workers/{worker_id}/public-profile`, `/workers/directory`) MUST use an explicit field allowlist and NEVER expose private verification evidence IDs, file paths, reviewer notes, home addresses, raw contact details (when masked), or suspended profiles. Private evidence files MUST be stored outside public static directories.
3. **TB-W3 Worker Self-Management vs. Authorized Verification Reviewer (`VERIFICATION_ADMIN`):** Workers may create/update their own profile, upload evidence, and submit/resubmit verification requests, but MUST NEVER self-approve, assign themselves as reviewer, read internal reviewer notes, or inspect another worker's evidence.
4. **TB-W4 Reviewer Conflict-of-Interest & Concurrency Boundary:** Even an authorized `VERIFICATION_ADMIN` / `ADMIN` / `SUPER_ADMIN` MUST be blocked from reviewing their own worker profile or verification request. Concurrent review decisions (`approve` vs `reject` vs `request-corrections`) MUST serialize atomically via compare-and-swap (CAS).

### 1.2 Protected Assets
- Private verification evidence files (identity documents, NVQ/TVEC certificates, trade licenses) and metadata (`worker_evidence_files`).
- Verification request state machine, immutable decision history, and internal reviewer notes (`worker_verification_requests`).
- Worker profiles, contact visibility preferences, skills, portfolio items, and qualifications (`worker_profiles` + backward-compatible `users` sync).
- Abuse/impersonation reports (`worker_profile_reports`) and redacted audit trails (`worker_audit_logs`).

---

## 2. STRIDE Threat Register & Mitigations (`WORK-THR-01`..`12`)

| Threat ID | STRIDE / OWASP | Threat Vector & Failure Mode | Required Control (Mapped Task) | Verification Target |
|---|---|---|---|---|
| **WORK-THR-01** | Information Disclosure / `API1` BOLA | Another worker, client, or unauthenticated user downloads or lists a worker's private verification evidence by guessing `evidence_id` or `request_id`. | Store private evidence outside public static mounts; enforce owner-or-assigned-reviewer authorization on every evidence read/download (`403` fail-closed) and audit every access (`Tasks 009, 016, 017, 021, 026, 028, 029`). | `test_worker_evidence_service.py`, `test_worker_verification_security.py` |
| **WORK-THR-02** | Tampering / Path Traversal | Crafted filenames (`../../.env`, symlinks, null bytes) in portfolio or evidence uploads escape storage root or overwrite arbitrary files. | Ignore client filenames on disk; generate UUID storage keys; verify `realpath` containment within private/portfolio root; reject symlinks (`Tasks 009, 017, 021, 025, 029`). | `test_private_evidence_storage.py`, `test_worker_verification_security.py` |
| **WORK-THR-03** | Tampering / Malicious Upload (`API4`) | Attacker uploads executable, polyglot, script, oversized file, or malware disguised as `image/jpeg` or `application/pdf`. | Enforce strict extension + MIME + magic-byte inspection (Pillow decode for images, `%PDF-` header validation for PDF), bounded file size limits, and fail-closed `MalwareScannerPort` boundary before persistence (`Tasks 009, 017, 021, 026`). | `test_private_evidence_storage.py`, `test_worker_evidence_service.py` |
| **WORK-THR-04** | Spoofing / Badge Forgery (`API3` BOPLA) | Worker sends `verified: true`, `verification_status: "APPROVED"`, or fake qualification verification flags in `PUT /worker/profile` or `POST /worker/qualifications`. | Strict Pydantic allowlists strip server-owned fields; verification badge is derived purely from authorized reviewer decisions and active non-expired qualifications (`Tasks 004, 007, 011, 019, 023, 024`). | `test_worker_projection.py`, `test_worker_verification_security.py` |
| **WORK-THR-05** | Elevation of Privilege / Conflict of Interest | A user holding both a worker profile and `VERIFICATION_ADMIN`/`ADMIN` role attempts to assign or approve their own verification request. | Explicit conflict-of-interest guard (`reviewer_user_id != request.worker_user_id`) enforced in both domain invariants and service layer (`403`) with audit logging (`Tasks 008, 022, 028, 029`). | `test_verification_workflow_domain.py`, `test_worker_verification_security.py` |
| **WORK-THR-06** | Information Disclosure / Public Projection Leak | Public profile endpoint accidentally serializes `worker_evidence_files`, `reviewer_notes`, raw phone/email when masked, or internal audit IDs. | Build `PublicWorkerProfileProjection` exclusively from an explicit public allowlist; separate verified claims from self-reported claims (`Tasks 011, 023, 027, 029`). | `test_worker_projection.py`, `test_worker_verification_security.py` |
| **WORK-THR-07** | Tampering / Race Condition | Two reviewers simultaneously click `approve` and `reject` on the same verification request, or worker submits duplicate concurrent verification requests. | Enforce unique active-request guard (`DRAFT`/`SUBMITTED`/`IN_REVIEW`/`CHANGES_REQUESTED`) and atomic MongoDB CAS transitions keyed by `(request_id, version, expected_status)` (`Tasks 008, 015, 022, 029`). | `test_mongo_verification_repository.py`, `test_worker_verification_security.py` |
| **WORK-THR-08** | Repudiation / Evidence Tampering Post-Approval | Worker deletes or replaces an evidence file after verification submission or approval to erase audit provenance. | Lock evidence deletion whenever linked to an active or approved verification request; enforce retention metadata and immutable verification history (`Tasks 009, 016, 021, 026`). | `test_worker_evidence_service.py`, `test_worker_verification_security.py` |
| **WORK-THR-09** | Integrity / Stale Expired Credentials | Worker retains a "Verified" qualification badge indefinitely after certification `expiry_date` passes. | Dynamically evaluate `expiry_date` against UTC clock on read and projection; surface `EXPIRED` / `EXPIRING_SOON` badge state and support explicit renewal workflow (`Tasks 007, 011, 020, 023, 029`). | `test_worker_qualifications_domain.py`, `test_worker_verification_security.py` |
| **WORK-THR-10** | Spoofing / Impersonation & Suspended Visibility | Suspended worker profile remains publicly discoverable, or worker impersonates official IWS.LK staff/government authority in display name/bio. | Redact/hide suspended profiles from public projection and directory (`404`/suspended notice); enforce anti-impersonation term validation and profile reporting workflow (`Tasks 004, 011, 023, 027, 029`). | `test_worker_profile_domain.py`, `test_worker_verification_security.py` |
| **WORK-THR-11** | Information Disclosure / Reviewer Notes Leak | Internal reviewer notes or rejection rationale meant only for moderators leak to the worker or public profile. | Separate `internal_reviewer_notes` (admin-only) from `worker_feedback` (visible to worker on rejection/corrections) and exclude both from public projections (`Tasks 008, 022, 026, 028`). | `test_verification_workflow_service.py`, `test_admin_verification_routes.py` |
| **WORK-THR-12** | Information Disclosure / Audit & Log Redaction | Raw evidence storage paths, NIC numbers, emails, or bearer tokens leak into `worker_audit_logs` or error responses. | Redact sensitive keys and file paths in `WorkerAuditEvent` before persistence; use structured RFC-9457 error responses without stack traces (`Tasks 012, 016, 029`). | `test_worker_audit_domain.py`, `test_mongo_evidence_and_audit_repos.py` |

---

## 3. Explicit Non-Goals & Preserved Security Blockers

- **No Automated Identity Decisions:** FEAT-007 does not auto-approve identity documents via OCR/ML; every approval requires an authorized human reviewer decision.
- **SEC-001 Production Blocker:** Historical Google OAuth secret rotation remains pending owner confirmation and continues to block production deployment.
- **CVE-2026-137940 (`pillow==13.0.0`):** Remains `PENDING_OWNER_APPROVAL` (expires `2027-03-31`); all portfolio and evidence image decoding strictly uses `formats=("JPEG", "PNG", "WEBP")` without `PIL.ImageMath`.
