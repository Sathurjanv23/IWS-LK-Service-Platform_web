# FEAT-004 Master Plan — Enterprise Identity, Authentication, Session Management & Account Security

**Starting Verified `origin/main` SHA:** `462fca1a52484c467365271c3fb51df664d3b16e` (`PR #97` merged `2026-12-09T13:44:57Z`)  
**Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`  
**Workflow Model:** One focused commit & one PR per task (`001`–`060`+); **all PRs target `main`**; sequential branch ancestry; same-PR CI recovery; zero auto-merges; `FEAT-005` out of scope.

---

## Architecture & Security Goals
1. **Clean Architecture Identity Bounded Context:** Pure identity, session, MFA, recovery, passkey, and security-audit domain models & use cases in `app/modules/identity/`, backed by repository/security ports and MongoDB/cryptographic adapters in `app/infrastructure/`.
2. **Cryptographic & Token Hardening (`PYSEC-2026-4298`, `PYSEC-2026-1325`, `SEC-005`):**
   - Replace `python-jose` / `ecdsa` with maintained `PyJWT[crypto]`, explicit `alg` allowlist (`HS256`/`HS384`/`HS512`), `iss`/`aud`/`sub`/`jti`/`iat`/`nbf`/`exp`/`token_use` validation, signing-key rotation (`kid` / previous verification key), and short-lived `15m` default access tokens.
   - Replace silent 72-byte `bcrypt` truncation (`SEC-005`) with **Argon2id** (`argon2-cffi`), strict UTF-8 password policy validation, explicit legacy `bcrypt` verification & conditional race-safe automatic rehashing on login.
3. **Stateful Sessions, Rotation, Browser Cookies & CSRF:** Opaque high-entropy refresh tokens stored as SHA-256 HMAC digests in `auth_sessions`, atomic single-use rotation, token-family reuse detection, remote/bulk session revocation, `HttpOnly` refresh cookies + in-memory React access token, and Origin + Double-Submit/Header CSRF validation.
4. **Hardened Flows:** Public registration (privilege-escalation safe), atomic purpose-bound OTP verification, Google OAuth hardening (OIDC ID token verification + PKCE + `state` + `nonce` without URL JWT leakage; privilege-safe explicit OAuth linking), MongoDB-backed distributed-safe rate limiting, bounded temporary account lockouts, suspicious login signals, structured auth audit log, TOTP MFA + encrypted secrets + single-use recovery codes, WebAuthn/Passkeys (`py_webauthn`), and secure password recovery.
5. **Backward Compatibility:** Preserve existing MongoDB `users` `_id`, roles, profiles, private uploads, ML endpoints, legacy `/auth/*` + `/user/*` routes, `/api/v1/*` contracts, and English/Tamil/Sinhala UI identity.

---

## Increment Schedule (Tasks 001–060)

| Task | Branch | Base | Scope Summary |
| --- | --- | --- | --- |
| 001 | `feat/004-001-baseline-preflight` | `main` (`462fca1`) | Live baseline verification, dependency & index audit, Master Plan, Execution Manifest, Baseline Report |
| 002 | `feat/004-002-auth-threat-model` | `001` | Comprehensive STRIDE identity threat model, trust boundaries & test-control mapping |
| 003 | `feat/004-003-identity-adr` | `002` | Identity & session architecture ADRs (JWT, Argon2id, HttpOnly cookies, MFA, OAuth, passkeys) |
| 004 | `feat/004-004-identity-domain-entities` | `003` | Typed Identity domain entities (`EmailAddress`, `AuthCredential`, `ExternalIdentity`, `UserIdentity`) |
| 005 | `feat/004-005-account-status-vo` | `004` | Validated account lifecycle state machine (`PendingVerification`, `Active`, `Suspended`, `Disabled`) & throttling separation |
| 006 | `feat/004-006-identity-repository-contracts` | `005` | Protocol contracts for identity lookup, credential updates, external linking, security state & contracts tests |
| 007 | `feat/004-007-mongo-identity-repository` | `006` | MongoDB identity repository adapter preserving legacy compatibility & integration tests |
| 008 | `feat/004-008-identity-indexes-migration` | `007` | Additive idempotent identity index registration, duplicate scan check, and migration doc/tests |
| 009 | `feat/004-009-pyjwt-migration` | `008` | Migrate all JWT operations from `python-jose` to `PyJWT[crypto]`, remove `python-jose`/`ecdsa`, clear JWT SCA debt |
| 010 | `feat/004-010-jwt-config-claims` | `009` | Validated JWT issuer/audience/purpose config, rotation key support, and strict algorithm allowlist |
| 011 | `feat/004-011-access-token-service` | `010` | Short-lived (`15m` default) access token issuance with minimal claims (`sub`, `jti`, `sid`, `token_use`) |
| 012 | `feat/004-012-token-validation-middleware` | `011` | Hardened token verification middleware (`iss`, `aud`, `nbf`, `exp`, `alg`, session revocation checks) |
| 013 | `feat/004-013-argon2id-hashing` | `012` | Argon2id password hasher (`argon2-cffi`) with bounded concurrency guard & cost unit tests |
| 014 | `feat/004-014-password-policy` | `013` | Long/Unicode UTF-8 password policy validation (no silent truncation), common-password check & boundary tests |
| 015 | `feat/004-015-legacy-bcrypt-compat` | `014` | Explicit `SEC-005` legacy bcrypt verification distinguishing unambiguous vs >72-byte ambiguous legacy hashes |
| 016 | `feat/004-016-password-rehashing` | `015` | Conditional atomic background/login migration from `bcrypt` to `argon2id` (`security_version` safe CAS) |
| 017 | `feat/004-017-session-domain-model` | `016` | Pure session domain entity (session ID, family ID, idle/absolute expiry, revocation reason, untrusted device metadata) |
| 018 | `feat/004-018-session-repository` | `017` | `SessionRepository` protocol & MongoDB adapter with ownership scoping & atomic operations |
| 019 | `feat/004-019-session-indexes` | `018` | Session & token lookup indexes + TTL cleanup (never relying solely on TTL for expiry checks) |
| 020 | `feat/004-020-refresh-token-generation` | `019` | CSPRNG opaque refresh token generator & domain token factory |
| 021 | `feat/004-021-refresh-token-storage` | `020` | HMAC-SHA256 refresh digest storage & constant-time verification without leaking raw tokens |
| 022 | `feat/004-022-refresh-token-rotation` | `021` | Single-use atomic refresh rotation (`find_one_and_update`) issuing new refresh + access tokens |
| 023 | `feat/004-023-token-reuse-detection` | `022` | Refresh token family reuse detection, revocation cascade, bounded concurrent-refresh grace handling & tests |
| 024 | `feat/004-024-session-revocation` | `023` | Current, individual remote, bulk logout-all, password-reset & suspension session revocation services |
| 025 | `feat/004-025-secure-cookies` | `024` | Explicit `HttpOnly` cookie helper (`Secure` in prod, `SameSite`, scoped path, dev config, clearing) |
| 026 | `feat/004-026-csrf-protection` | `025` | Origin validation + signed/double-submit CSRF middleware for cookie-authenticated endpoints & CORS header update |
| 027 | `feat/004-027-login-use-case` | `026` | Clean Identity `LoginUseCase` issuing sessions & MFA challenges without leaking enumeration or raw secrets |
| 028 | `feat/004-028-refresh-endpoint` | `027` | Cookie-backed `/auth/refresh` & `/api/v1/auth/refresh` endpoint with CSRF & rotation error handling |
| 029 | `feat/004-029-logout-endpoint` | `028` | Idempotent CSRF-protected `/auth/logout` & `/api/v1/auth/logout` revoking server session + clearing cookie |
| 030 | `feat/004-030-device-session-apis` | `029` | Authenticated active session listing, current-session flag, remote session revoke, and logout-other-devices APIs |
| 031 | `feat/004-031-registration-hardening` | `030` | Clean registration use case blocking public admin roles with race-safe Mongo uniqueness |
| 032 | `feat/004-032-secure-otp-generation` | `031` | CSPRNG 6-digit OTP generation, HMAC-SHA256 digesting, expiry/attempt/cooldown domain config |
| 033 | `feat/004-033-otp-lifecycle-verification` | `032` | Atomic OTP consumption, purpose/destination binding, anti-replay, cooldowns & race tests |
| 034 | `feat/004-034-email-verification-flow` | `033` | Clean email verification, resend & authenticated email-change verification use cases with mocked SMTP in tests |
| 035 | `feat/004-035-google-oauth-hardening` | `034` | Authorization code + `state` + `nonce` + PKCE + server-side token exchange & OIDC ID token verification (removes `?token=` URL leak) |
| 036 | `feat/004-036-oauth-account-linking` | `035` | Explicit OAuth link/unlink endpoints preventing automatic takeover of existing privileged accounts & protecting last auth factor |
| 037 | `feat/004-037-auth-rate-limiting` | `036` | Atomic MongoDB-backed distributed-safe rate limiter across login, register, OTP, refresh, recovery, MFA & passkeys |
| 038 | `feat/004-038-account-lockout-policy` | `037` | Atomic failed-login throttling & temporary lockout separated cleanly from permanent admin suspension |
| 039 | `feat/004-039-suspicious-login-detection` | `038` | Conservative heuristic security signals (new device/UA, failure bursts, refresh anomalies, MFA bursts) + user alert notifications |
| 040 | `feat/004-040-auth-audit-logging` | `039` | Structured `auth_audit_logs` repository, redaction guarantees, user security-activity API & admin audit view |
| 041 | `feat/004-041-mfa-domain-foundation` | `040` | MFA domain models, enrollment states, and short-lived purpose-bound partial-auth MFA challenge service |
| 042 | `feat/004-042-totp-enrollment` | `041` | `pyotp` secret generation, AES-GCM authenticated TOTP encryption, local SVG QR provisioning & verification activation |
| 043 | `feat/004-043-totp-login-verification` | `042` | Login MFA challenge step enforcing time-step anti-replay, attempt caps & single-use challenge consumption |
| 044 | `feat/004-044-recovery-codes` | `043` | High-entropy single-use recovery code generation, Argon2/HMAC digest storage, atomic redemption & step-up regeneration |
| 045 | `feat/004-045-mfa-management-apis` | `044` | Authenticated MFA status, setup, enable, disable & recovery regeneration endpoints requiring recent auth + notification |
| 046 | `feat/004-046-passkey-repository` | `045` | Passkey credential domain model, `PasskeyCredentialRepository` & unique `credential_id` Mongo adapter |
| 047 | `feat/004-047-webauthn-registration` | `046` | `webauthn` challenge issuance & server-side attestation verification bound to configured RP ID & origin |
| 048 | `feat/004-048-webauthn-authentication` | `047` | Passkey assertion login + authenticated passkey list/rename/revoke APIs & virtual authenticator test coverage |
| 049 | `feat/004-049-forgot-password` | `048` | Anti-enumeration password recovery request flow using hashed single-use `auth_tokens` + rate limits |
| 050 | `feat/004-050-secure-password-reset` | `049` | Atomic reset token verification, Argon2id update, bulk session revocation & MFA preservation (no auto-login bypass) |
| 051 | `feat/004-051-change-password-security` | `050` | Hardened `/user/change-password` & `/api/v1/auth/change-password` requiring current password / step-up + session invalidation |
| 052 | `feat/004-052-frontend-auth-state` | `051` | Centralized React `AuthContext` (`unknown`, `loading`, `authenticated`, `mfa_required`, `unverified`, `expired`, `suspended`) |
| 053 | `feat/004-053-frontend-session-recovery` | `052` | Single-flight `/auth/refresh` + CSRF header integration in `api.js` + BroadcastChannel tab sync, removing `localStorage` access tokens |
| 054 | `feat/004-054-frontend-login-register` | `053` | Updated `Login.jsx`, `Register.jsx`, `VerifyOtp.jsx`, `AdminLogin.jsx` & OAuth cookie/exchange callback preserving EN/TA/SI UI |
| 055 | `feat/004-055-frontend-mfa-passkeys` | `054` | Modular React UI components for TOTP setup (inline SVG QR), MFA verify, recovery codes & WebAuthn passkey registration/login |
| 056 | `feat/004-056-frontend-security-settings` | `055` | Account Security Settings view: active device sessions, remote logout, security activity, password change, MFA, passkeys & OAuth links |
| 057 | `feat/004-057-frontend-password-recovery` | `056` | Refactored `ForgotPassword.jsx` & `ResetPassword.jsx` with password policy meter, history token cleanup & multilingual messages |
| 058 | `feat/004-058-auth-integration-regression` | `057` | Expanded integration, concurrency (`mongo:7`), security, and OpenAPI contract verification across all identity controls |
| 059 | `feat/004-059-playwright-auth-e2e` | `058` | Comprehensive Playwright E2E coverage (login/register/OTP/refresh/logout/MFA/recovery/passkey virtual authenticator/EN-TA-SI) |
| 060 | `feat/004-060-final-verification` | `059` | Full cumulative QA/DevSecOps verification, all FEAT-004 documentation updates & final cumulative integration PR to `main` |
