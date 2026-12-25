# FEAT-004 Security Review — Enterprise Identity & Authentication Controls

**Review Scope:** `feat/004-001` through `feat/004-064` (`7f18de2` + final assurance docs)  
**Production Release Recommendation:** **HOLD PRODUCTION DEPLOYMENT** until owner confirms `SEC-001` Google OAuth rotation and signs off on `CVE-2026-137940` (`PENDING_OWNER_APPROVAL`).

---

## 1. Security Findings Remediated in FEAT-004

| ID | Pre-FEAT-004 Issue | Remediated Control | Verification Evidence | Status |
| --- | --- | --- | --- | --- |
| `PYSEC-2026-4298` & `PYSEC-2026-1325` | `python-jose==3.5.0` & transitive `ecdsa==0.19.2` advisories | Removed `python-jose`/`ecdsa`; migrated JWT signing/verification to `PyJWT[crypto]==2.15.1`, strict `alg` allowlist, `15m` TTL, `iss`/`aud`/`sub`/`jti`/`sid`/`nbf`/`exp`/`token_use`, `kid` rotation | `test_jwt_verification_middleware.py`, `scripts/run-sca-audit.py` | **RESOLVED** (`PR #106`, `#111`, `#112`) |
| `SEC-005` | Silent 72-byte UTF-8 password truncation under `passlib` bcrypt | Replaced primary hashing with `Argon2id` (`argon2-cffi==25.1.0`), full UTF-8 policy checks, explicit `<=72B` legacy bcrypt verifier, and atomic CAS upgrade on login | `test_argon2id_hasher.py`, `test_password_policy.py`, `test_legacy_bcrypt_sec005.py`, `test_password_migration.py` | **RESOLVED** (`PR #113–#116`) |
| Browser Token & Session Security | `localStorage` JWTs, stateless 1h tokens, no rotation/revocation, CSRF cookie name mismatch | Moved access token to React memory, issued `HttpOnly` access/refresh cookies backed by `auth_sessions` single-use opaque refresh rotation & reuse family revocation; enforced `Origin`/`Referer` + double-submit `X-CSRF-Token` aligned to `iws_csrf` | `test_csrf_protection.py`, `test_refresh_endpoint.py`, `test_logout_endpoints.py`, `httpClient.test.mjs`, CDP E2E | **RESOLVED** (`PR #117–#128`, `#152–#153`, `#172`) |
| Pre-Auth Flows & OAuth | Plaintext DB tokens, `?token=` OAuth URL leak, missing OIDC PKCE/nonce/state | Replaced `tokens` plaintext secrets with HMAC-hashed single-use `auth_tokens`; added RS256 OIDC ID-token + PKCE/state/nonce + `?oauth_code=` exchange + explicit linking; anti-enumeration `/forgot-password` + session-revoking `/reset-password`; URL token scrubbing on UI | `test_auth_token_service.py`, `test_google_oauth_hardening.py`, `test_oauth_account_linking.py`, `test_forgot_password_security.py`, `test_secure_password_reset.py` | **RESOLVED** (`PR #129–#135`, `#149–#151`, `#170`) |
| MFA, Passkeys & Step-Up | No MFA, no WebAuthn, stale challenge tokens | Added AES-256-GCM encrypted TOTP secrets, inline SVG QR (`segno`), atomic TOTP slot replay protection, hashed recovery codes, single-use `auth_mfa_challenges` JTI tracking (max 5 attempts), `webauthn==3.0.1` ES256 passkeys, and 15m `require_recent_auth` factor-removal guard | `test_mfa_challenge_and_cipher.py`, `test_totp_service_and_replay.py`, `test_mfa_challenge_single_use.py`, `test_recent_auth_factor_removal.py`, CDP passkey E2E | **RESOLVED** (`PR #141–#148`, `#166`, `#168`, `#172`) |
| Upload Decoder Defense-in-Depth | Unrestricted Pillow format probing in `upload_profile_photo` | Enforced explicit `Image.open(..., formats=("JPEG", "PNG", "WEBP"))` decoding with spoofed-TIFF rejection regression test | `test_profile_photo_and_roles.py` (`PR #164`) | **HARDENED** |

---

## 2. Open Security Governance & Blockers (Preserved Unbypassed)
1. **`SEC-001` (Critical Operational Blocker):** Pre-PR#2 Google OAuth credential exposure remains tracked until the owner confirms secret rotation in Google Cloud Console and configures `SEC_001_OAUTH_ROTATED` cleanly for deployment.
2. **`CVE-2026-137940` (`pillow==13.0.0`, Time-Bound Exception):** `GHSA-rr9w-vmjp-9cg9` has `fix_versions=[]` upstream (`PIL.ImageMath` unreferenced anywhere in `backend/`; decoders locked to `JPEG/PNG/WEBP`). Status remains `PENDING_OWNER_APPROVAL` until `2027-03-31` in `docs/devsecops/security-exceptions.json`.
3. **Swagger UI `/docs` SRI (`ZAP 90003`, Low/Medium DAST Note):** Pre-existing Swagger UI CDN SRI alert on `/docs` remains documented for release-hardening configuration (`FEAT-003` / `FEAT-025`).
4. **Scoped RBAC & Multi-Tenant Boundaries:** Scoped domain permission matrices and tenant isolation boundaries remain assigned to **`FEAT-005`** and **`FEAT-006`** respectively.
