# FEAT-004 Implementation Report — Enterprise Identity, Authentication, Session Management & Account Security

**Feature Scope:** Tasks `001–064` + CI recovery `fix/004-056a` (`PR #98–#155`, `#164–#172`, plus final assurance Task `064`)  
**Starting `origin/main` Baseline:** `462fca1a` -> **Verified Cumulative Implementation Head:** `feat/004-063-e2e-auth-workflows` (`7f18de2`)

---

## 1. Delivered Backend Capabilities

### 1.1 Identity Domain, Repository & Schema Architecture (`app/modules/identity/`, `app/infrastructure/database/`)
- **Domain Entities & Policies:** `EmailAddress`, `AuthCredential`, `ExternalIdentity`, `AccountStatus` (`PendingVerification`, `Active`, `Suspended`, `Disabled`), transition rules, `LoginThrottleState`, `PasswordPolicy`, `SessionEntity`, `DeviceMetadata` (`/24` masked IP), `AuthTokenEntity`, `OAuthTransaction` / unlink guards, `MfaEnrollmentState`, `RecoveryCodeService`, `PasskeyCredentialEntity` (`validate_sign_count_progression`), and `AuthAuditEvent`.
- **Additive MongoDB Collections & Indexes (`app/infrastructure/database/mongo.py`):**
  - `users`: added `normalized_email` (unique sparse), `google_id` (unique sparse), `(external_identities.provider, external_identities.provider_subject)` (unique sparse), and `login_locked_until`. Backfill helper provided in `migrations/identity_backfill.py`.
  - New collections: `auth_sessions`, `auth_tokens`, `auth_audit_logs`, `webauthn_credentials`, `auth_rate_limits`, and `auth_mfa_challenges`, all indexed with explicit TTL cleanup where time-bound.

### 1.2 Cryptography, JWT & Password Hardening (`app/infrastructure/security/`, `app/utils/auth.py`)
- **JWT Stack (`PyJWT[crypto]==2.15.1`):** Replaced `python-jose` and transitive `ecdsa` completely (`Task 009`), eliminating `PYSEC-2026-4298` and `PYSEC-2026-1325`. Enforced `15m` default TTL, `iss`, `aud`, `sub`, `jti`, `sid`, `iat`, `nbf`, `exp`, `token_use`, `kid`, algorithm allowlist (`HS256`/`HS384`/`HS512`), and signing-key rotation verification (`JWT_PREVIOUS_SECRET_KEY`).
- **Password Hashing (`SEC-005` Remediated):** Replaced `passlib` 72-byte silent truncation with `Argon2PasswordService` (`argon2-cffi==25.1.0`, `64 MiB` / `t=3` / `p=1`, bounded concurrency semaphore), full UTF-8 password validation, explicit legacy `bcrypt` compatibility verification, and transparent atomic compare-and-swap upgrade to Argon2id on login.

### 1.3 Stateful Sessions, Cookies, CSRF, Recovery, OAuth, MFA & Passkeys (`app/routes/`, `app/api/middleware/`)
- **Session Lifecycle:** Persistent `auth_sessions` with 384-bit CSPRNG opaque refresh tokens (HMAC-SHA256 digests), atomic single-use rotation (`/auth/refresh`), bounded rotation grace window, reuse family cascade revocation, `/auth/logout`, `/auth/logout-all`, `GET /auth/sessions`, and ownership-enforced `DELETE /auth/sessions/{session_id}` (mirrored under `/api/v1/auth/*`).
- **Browser Transport & CSRF:** `HttpOnly` refresh/access cookies paired with `iws_csrf` readable CSRF cookie and `CsrfProtectionMiddleware` enforcing `Origin`/`Referer` trust and double-submit `X-CSRF-Token` validation across post-auth mutating endpoints.
- **OAuth & Flow Token Hardening:** HMAC-hashed single-use `auth_tokens` for magic links, credential recovery, email change (`POST /auth/request-email-change`, `/auth/confirm-email-change`), and admin invites; Google OIDC RS256 ID-token + PKCE + `state` + `nonce` + single-use `/auth/oauth/exchange` replacing legacy `?token=` redirects; explicit authenticated OAuth link/unlink protected by sole-factor and 15-minute `require_recent_auth` checks.
- **Abuse Defense & Audit:** Atomic Mongo `auth_rate_limits`, temporary login lockout (`423` + `Retry-After`), suspicious login signal detection with fail-safe alerts (`notify_security_event`), and redacted `auth_audit_logs` surfaced via `GET /auth/security-activity` and `GET /admin/security-events`. Admin suspension/status revocation immediately revokes sessions and advances `tokens_valid_after`.
- **MFA & WebAuthn Passkeys (`/auth/mfa/*`, `/auth/passkeys/*`):** `pyotp` secrets sealed with HKDF + AES-256-GCM AAD envelopes, local `segno` inline SVG QR codes (zero third-party image CDN), atomic `claim_totp_slot` replay guard, 8 Crockford single-use hashed recovery codes, single-use `auth_mfa_challenges` JTI tracking (max 5 failed attempts), and `webauthn==3.0.1` ES256 passkey registration, discoverable assertion login, MFA step-up completion, rename, and deletion.

---

## 2. Delivered Frontend Capabilities (`frontend/src/`)
- **Centralized Auth & Transport:** 7-state `AuthContext` (`unknown`, `loading`, `authenticated`, `mfa_required`, `unverified`, `expired`, `suspended`), `BroadcastChannel` multi-tab sync, `ProtectedRoute`/`PublicOnlyRoute` guards, memory-only bearer token (zero `localStorage` JWT storage), single-flight `/auth/refresh` deduplication, and `httpClient.js` automatic `X-CSRF-Token` injection reading `iws_csrf`.
- **Modular Security & Recovery Flows:** Hardened `Login.jsx` (including proper `saveAuth` `MFA_REQUIRED` return state handling discovered and resolved via Playwright E2E), `AdminLogin.jsx`, `Register.jsx`, `VerifyOtp.jsx`, `ForgotPassword.jsx`, `ResetPassword.jsx`, `MagicLogin.jsx`, and `AdminAcceptInvite.jsx` (history URL token scrubbing via `replaceState`, zero `alert()`, live `evaluatePasswordPolicy`), plus `AccountSecurityPanel.jsx`, `TotpEnrollmentCard.jsx`, `MfaChallengePanel.jsx`, `PasskeyManagerPanel.jsx`, and `PasskeyLoginButton.jsx` integrated into `Profile.jsx?tab=security` with EN/TA/SI translations.

---

## 3. Preserved Functionality & Deferred Scope Boundaries
- Existing MongoDB `_id` accounts, legacy routes, `/api/v1` parity, private `/uploads` access controls, ML artifacts (`scikit-learn==1.6.1`), and EN/TA/SI workspace behavior remain intact.
- Scoped RBAC permissions expansion (`FEAT-005`), multi-tenancy (`FEAT-006`), external object storage/AV (`FEAT-007/009`), and Keycloak/OIDC federation beyond Google remain cleanly outside FEAT-004.
