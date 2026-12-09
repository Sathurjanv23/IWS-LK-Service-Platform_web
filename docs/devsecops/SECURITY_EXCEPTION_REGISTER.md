# Security Exception Register

This register governs all time-bound dependency and operational security exceptions in IWS.LK.
Machine-readable enforcement rules are stored in `docs/devsecops/security-exceptions.json` and validated automatically by `scripts/run-sca-audit.py`.

## Policy Rules
1. Unapproved **critical** or **high** advisories across either runtime (`prod`) or development/CI (`dev`) dependencies fail CI immediately.
2. Any expired exception automatically fails CI until either remediated or explicitly re-approved by the owner.
3. Development dependencies are **not** exempted merely because they are excluded from browser bundles; CI/build supply-chain exposure is evaluated equally.

## Active Time-Bound Dependency Exceptions

| Exception ID | Ecosystem | Package & Version | Scope | Severity | Rationale | Compensating Controls | Owner | Approval Status | Expires | Target Remediation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `PYSEC-2026-4298` | PyPI | `python-jose==3.5.0` | Runtime direct | High | Upstream provides no patched release (`fix_versions: []`) | `HS256`-only algorithm allowlist in `app/core/settings.py` and `app/utils/auth.py`; strict `exp`/`sub` validation; migration to PyJWT scheduled | Repository Owner / Security Lead | `PENDING_OWNER_APPROVAL` | `2027-03-31` | `FEAT-004` |
| `PYSEC-2026-1325` | PyPI | `ecdsa==0.19.2` | Runtime transitive | Medium | Upstream maintainers have not issued a patch | Asymmetric ECDSA verification disabled (`HS256`-only allowlist); package removed alongside `python-jose` | Repository Owner / Security Lead | `PENDING_OWNER_APPROVAL` | `2027-03-31` | `FEAT-004` |

## Active Operational Production Blockers (Not Bypassed)

| Finding ID | Description | Status | Production Gate Impact | Owner |
| --- | --- | --- | --- | --- |
| `SEC-001` | Historical Google OAuth client secret exposure in pre-FEAT-001 Git commits (plaintexts removed from current tree in PR #2) | **PENDING OWNER ROTATION** | **PRODUCTION DEPLOYMENT BLOCKED** until revoked/rotated in Google Cloud Console | Repository Owner |
| `SEC-005` | Legacy `bcrypt` 72-byte password truncation behavior | Assigned to identity overhaul | Tracked for `FEAT-004` password policy hardening | Auth Engineering |
