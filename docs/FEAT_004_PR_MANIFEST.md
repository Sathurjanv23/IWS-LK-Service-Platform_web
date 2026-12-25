# FEAT-004 Pull Request & Manual Merge Manifest

**Starting Verified `origin/main` SHA:** `462fca1a52484c467365271c3fb51df664d3b16e` (`PR #97`, merged `2026-12-09T13:44:57Z`)  
**Current Verified `origin/main` SHA (Prior to Final Remaining Merges):** `f074c81fad99c70ac1491f0df6e53210b0a30292` (includes `PR #98`–`PR #155` and `PR #164`–`PR #171` already manually merged into `main`)  
**Workflow Policy Applied:** Every implementation PR targets `main`; sequential stacked branch ancestry; same-PR CI recovery; zero automatic merges or closes.

---

## Remaining Open PRs — Exact Safe Manual Merge Order

All prior FEAT-004 increments (`#98–#155` and `#164–#171`) are already merged in `origin/main` (`f074c81`). Only the final cumulative E2E verification branch and this final assurance documentation branch remain open:

| Merge Order | PR # | Branch | Target Branch | Head SHA | CI Status | Mergeability | Scope Summary |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Safe Merge #1** | **#172** | `feat/004-063-e2e-auth-workflows` | `main` | `7f18de2fffdd05ed3f95b2f5aeb9857d917b3a15` | **PASS (6/6)** (`51760056528`, `51760056641`, `51760056550`) | `MERGEABLE` | Playwright Chromium E2E auth/MFA/recovery/passkey suite (`7 passed`), local E2E SMTP sink (`e2e/helpers/smtpSink.py`), `httpClient.js` `iws_csrf` alignment, and `Login.jsx` `MFA_REQUIRED` return fix |
| **Safe Merge #2** | **Pending PR publish (created from this branch)** | `feat/004-064-final-assurance-and-docs` | `main` | Committed on `feat/004-064-final-assurance-and-docs` | Run automatically upon PR publish | Stacked cleanly on `7f18de2` | Final FEAT-004 closure verification, security review, implementation summary, and updated repository status/audit documentation |

> **Manual Merge Note:** After verifying the new Task `064` PR reaches **6/6 PASS**, merge PR `#172` first (`Create a merge commit` or fast-forward merge), then merge the Task `064` closure PR to bring `main` cleanly to full FEAT-004 completion before starting **FEAT-005**.

---

## Complete Merged FEAT-004 PR History (`#98`–`#171`)

| Range | State | Merge Commits / Notes |
| --- | --- | --- |
| `PR #98` – `PR #107` | **MERGED** into `main` | Tasks `001–010`: Preflight, Auth Threat Model, Identity ADRs (`ADR-008..011`), Identity domain/value objects, repository contracts/Mongo adapter, additive indexes/backfill, `PyJWT[crypto]==2.15.1` migration (removing `python-jose`/`ecdsa`), JWT key rotation config |
| `PR #108` – `PR #110` | **MERGED** (Dependabot) | `eslint-stack`, `actions/checkout` v7.0.1, `actions/setup-node` v7.2.0 |
| `PR #111` – `PR #155` | **MERGED** into `main` | Tasks `011–055`: 15m access tokens & hardened verification, Argon2id + UTF-8 policy + `SEC-005` legacy `bcrypt` CAS rehash, `auth_sessions` single-use opaque refresh rotation & reuse cascade, `HttpOnly` cookies, CSRF + Origin middleware, registration/OTP/email-change hardening, OIDC PKCE + `?oauth_code=` exchange + explicit OAuth linking, Mongo rate limits & lockouts, suspicious login alerts & `auth_audit_logs`, AES-GCM TOTP MFA + recovery codes + WebAuthn ES256 passkeys, anti-enumeration password reset/change-password, React `AuthContext`, memory-only tokens + single-flight refresh, modular MFA/passkey UI components |
| `PR #156` – `PR #158` | **CLOSED** (Superseded Dependabot) | Superseded by grouped Dependabot PRs `#160`, `#161`, `#163` |
| `PR #159` – `PR #163` | **MERGED** (Dependabot) | `@playwright/test 1.66.0`, backend dev/runtime minor groups, `eslint 10.17.0`, frontend minor-patch group |
| `PR #164` (`02ea829`) | **MERGED** into `main` | Main CI recovery: dynamic TTL dates in session/refresh tests, `upload_profile_photo` `JPEG/PNG/WEBP` decoder restriction + `pillow==13.0.0` `CVE-2026-137940` exception (`PENDING_OWNER_APPROVAL`, exp `2027-03-31`) |
| `PR #165` – `PR #167` | **MERGED** into `main` | Tasks `056–058`: Admin suspension immediate session revocation, single-use MFA challenge tokens (`auth_mfa_challenges`), fail-safe credential/security change alerts |
| `PR #168` – `PR #171` | **MERGED** into `main` | Tasks `059–062`: 15m recent-auth factor removal guard, Profile Account Security tab & recovery UI hardening, comprehensive auth concurrency, API parity & regression tests (`256` pytest, `19` FE unit tests) |
