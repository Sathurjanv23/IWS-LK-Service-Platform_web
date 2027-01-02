# ADR-020: Verification Badge Derivation, Conflict-of-Interest & Expiry Policy

- **Status:** Proposed (FEAT-007)
- **Date:** 2027-01-02
- **Related:** ADR-012, ADR-013, WORK-THR-04, WORK-THR-05, WORK-THR-06, WORK-THR-09, WORK-THR-10

## Context
Clients rely on worker verification badges to assess trust. If workers could self-assert verified flags, if reviewers could approve their own profiles, or if expired certificates stayed permanently verified, platform trust would be compromised.

## Decision
1. **No Automated Identity Decisions:** Verification status transitions to `APPROVED` only through an explicit authorized human reviewer action (`VERIFICATION_ADMIN`, `ADMIN`, or `SUPER_ADMIN`).
2. **Conflict-of-Interest (COI) Guard:** A reviewer MUST NOT assign, approve, reject, or request corrections on their own worker verification request (`reviewer_user_id != request.worker_user_id`, enforced in both domain invariants and service layer).
3. **Atomic Concurrency Control:** Only one active verification request (`DRAFT`, `SUBMITTED`, `IN_REVIEW`, `CHANGES_REQUESTED`) may exist per worker at a time. Review decisions use MongoDB compare-and-swap (CAS) on `(request_id, version, status)` to prevent double-decisions.
4. **Dynamic Expiry & Claim Separation:** Public profile projections derive badges dynamically at read time:
   - Clearly distinguish `verified_claims` (reviewer-approved and non-expired) from `self_reported_claims`.
   - Flag qualifications as `ACTIVE`, `EXPIRING_SOON` (within 30 days), or `EXPIRED` against UTC time; expired qualifications lose active verified status until renewed and re-verified.
5. **Strict Public Allowlist & Suspended Redaction:** Public endpoints serialize exclusively from `PublicWorkerProfileProjection`. Suspended worker profiles are hidden/redacted from public reads and directory listings.

## Consequences
- Eliminates badge forgery, stale expired certifications, and self-review abuse while providing transparent trust indicators to clients.
