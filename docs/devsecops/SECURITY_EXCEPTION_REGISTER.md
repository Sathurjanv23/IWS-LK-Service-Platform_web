# Security Exception Register

This register governs all time-bound dependency and operational security exceptions in IWS.LK.
Machine-readable enforcement rules are stored in `docs/devsecops/security-exceptions.json` and validated automatically by `scripts/run-sca-audit.py`.

## Policy Rules
1. Unapproved **critical** or **high** advisories across either runtime (`prod`) or development/CI (`dev`) dependencies fail CI immediately.
2. Any expired exception automatically fails CI until either remediated or explicitly re-approved by the owner.
3. Development dependencies are **not** exempted merely because they are excluded from browser bundles; CI/build supply-chain exposure is evaluated equally.

## Active Time-Bound Dependency Exceptions

| Exception ID | Ecosystem | Package | Scope | Status | Expires On | Compensating Controls | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`) | PyPI | `pillow==13.0.0` | Runtime (`user_routes.upload_profile_photo`) | `PENDING_OWNER_APPROVAL` (upstream `fix_versions=[]`) | `2027-03-31` | `PIL.ImageMath` is never imported or invoked in `backend/`; `upload_profile_photo` restricts Pillow decoders strictly to `formats=("JPEG", "PNG", "WEBP")`, blocking TIFF decoding even with spoofed `Content-Type`. Upgrade once upstream `pillow` releases a fixed version. | Repository Owner / Security Lead |

## Resolved Dependency Exceptions (FEAT-004 Task 009)

| Exception ID | Ecosystem | Former Package | Resolution |
| --- | --- | --- | --- |
| `PYSEC-2026-4298` | PyPI | `python-jose==3.5.0` | Replaced with `PyJWT[crypto]==2.15.1` in Task 009; `python-jose` removed from `backend/requirements.txt` and runtime environment |
| `PYSEC-2026-1325` | PyPI | `ecdsa==0.19.2` | Transitive dependency eliminated with removal of `python-jose` in Task 009 |

## Active Operational Production Blockers (Not Bypassed)

| Finding ID | Description | Status | Production Gate Impact | Owner |
| --- | --- | --- | --- | --- |
| `SEC-001` | Historical Google OAuth client secret exposure in pre-FEAT-001 Git commits (plaintexts removed from current tree in PR #2) | **PENDING OWNER ROTATION** | **PRODUCTION DEPLOYMENT BLOCKED** until revoked/rotated in Google Cloud Console | Repository Owner |
| `SEC-005` | Legacy `bcrypt` 72-byte password truncation behavior | **REMEDIATED IN FEAT-004 (Tasks 014–016)** | Argon2id primary + non-truncating UTF-8 policy + atomic CAS login rehash active | Auth Engineering |
