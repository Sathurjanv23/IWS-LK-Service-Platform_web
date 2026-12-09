# ADR-010: Browser Credential Storage, CSRF Defense, and Hardened OAuth Linking

- **Status:** Proposed (FEAT-004 Tasks `025`–`026`, `035`–`036`, `052`–`053`)
- **Context:** The React SPA currently persists long-lived access tokens in `localStorage` and consumes OAuth tokens via `?token=` query redirects, creating XSS exfiltration, browser history leakage, CSRF, and OAuth account-takeover risks.
- **Decision:**
  1. **Browser Storage Model:** Store long-lived refresh tokens strictly in **`HttpOnly` cookies** (`Secure=True` in production/staging, configurable `False` on local HTTP dev, explicit `SameSite` policy, scoped path) and keep short-lived access tokens **in React memory only** inside a centralized `AuthContext` with single-flight `/auth/refresh` recovery and multi-tab `BroadcastChannel` coordination. Remove access token persistence from `localStorage`.
  2. **CSRF Defense:** Protect every cookie-authenticated state-changing endpoint (`/auth/refresh`, `/auth/logout`, security settings) using explicit `Origin` / allowed-origin checks **plus** a verified CSRF token (`X-CSRF-Token` double-submit/header validation) rather than relying solely on CORS.
  3. **Hardened Google OAuth & Account Linking:** Enforce Authorization Code + `PKCE` (`S256`) + CSPRNG `state` + `nonce`, verify Google OIDC ID token `iss`/`aud`/`sub`/`email_verified`, establish an `HttpOnly` refresh cookie + one-time opaque exchange or immediate memory-hydrated session (never exposing JWTs in URL `?token=`), forbid automatic merging into privileged accounts (`ADMIN`/`SUPER_ADMIN`), and require authenticated ownership + recent step-up before linking/unlinking external identities (blocking removal of a user's last authentication method).
- **Alternatives Considered:**
  - Continuing `localStorage` JWT storage with shorter TTL: rejected because refresh credentials in JS-readable storage remain extractable by any XSS gadget.
  - Using `SameSite=None` cookies across environments: rejected because cross-site cookie transmission increases CSRF surface unnecessarily for same-site or explicit API origins.
- **Consequences & Limitations:** Cross-origin deployments (e.g., separate frontend/API domains) require aligned cookie domain / `SameSite` / CORS credentials configuration in `EnterpriseSettings`.
- **Reversal Conditions:** Native mobile apps (`FEAT-023`) will use OS keychain / secure storage refresh tokens behind explicit non-cookie client transport while keeping browser clients on `HttpOnly` cookies.
