# FEAT-004 Identity & Access Architecture Specification

**Status:** Architecture Blueprint (Implemented incrementally across Tasks `004`–`057`; see `FEAT_004_EXECUTION_MANIFEST.md` for live task state)  
**Architectural Decision Records:** `ADR-008` through `ADR-011` (`docs/architecture/adr/`)

---

## 1. Bounded Context & Layer Responsibilities
All identity behavior stays inside the FastAPI Clean Architecture modular monolith (no Keycloak, no separate identity microservice):

- **Domain Layer (`backend/app/modules/identity/domain.py`):** Zero FastAPI/PyMongo imports (`test_architecture_rules.py` enforced). Houses value objects (`EmailAddress`, `AuthCredential`), lifecycle state machine (`PendingVerification`, `Active`, `Suspended`, `Disabled`), temporary throttling vs permanent admin suspension rules, `SessionEntity`, `MfaChallenge`, and `PasskeyCredentialEntity`.
- **Repository & Security Ports (`backend/app/modules/identity/repositories.py`):** Typed `Protocol` contracts for identity persistence, credential rehashing CAS, opaque refresh sessions, single-use auth tokens, distributed-safe rate limits, passkey storage, and security audit logging.
- **Application Use Cases (`backend/app/modules/identity/application.py` + sub-modules):** Framework-agnostic login, registration, OTP verification, token refresh/reuse cascade, logout/session management, OAuth linking, MFA/TOTP/recovery, WebAuthn registration/assertion, password recovery/change, and account protection services.
- **Infrastructure Adapters (`backend/app/infrastructure/security/`, `backend/app/infrastructure/database/`):** `PyJWT` service, `Argon2id` + legacy `bcrypt` hasher, `AES-GCM` TOTP cipher, `pyotp`/`qrcode` local SVG provisioning, `webauthn` verifier, Google OIDC verifier, and MongoDB adapters for `users`, `auth_sessions`, `auth_tokens`, `auth_rate_limits`, `passkey_credentials`, and `auth_audit_logs`.
- **Presentation & Browser Integration (`backend/app/routes/`, `backend/app/api/v1/`, `frontend/src/`):** Legacy `/auth/*` + `/user/*` routes and `/api/v1/auth/*` mirrors sharing DI providers, `HttpOnly` cookie helpers, Origin/CSRF protection, and centralized React `AuthContext` + single-flight `httpClient` / `api.js` refresh logic.

---

## 2. Planned MongoDB Collections & Migration Guarantees
Existing collections (`users`, `tasks`, `applications`, `reviews`, `notifications`, `messages`, `files`, `tokens`) remain non-destructively preserved:
- `users`: Additive optional fields (`password_hash_version`, `security_version`, `external_identities`, `mfa_enabled`, `mfa_methods`, `totp_secret_enc`, `mfa_last_totp_step`, `recovery_codes_hashes`, `failed_login_attempts`, `locked_until`, `last_login_at`, `last_password_change_at`). Existing `_id`, `role`, `status`, profiles, and job references never alter.
- `auth_sessions` *(new)*: Indexed on `session_id` (`unique`), `refresh_token_hash` (`unique`), `(user_id, revoked_at)`, `family_id`, and `absolute_expires_at` (`TTL` cleanup supplement; business code always validates timestamps explicitly).
- `auth_tokens` *(new)*: Indexed on `token_hash` (`unique`), `(email, purpose)`, and `expires_at` (`TTL`). Replaces plaintext raw `tokens` storage for reset/magic/OTP/OAuth state/MFA challenges.
- `auth_rate_limits` *(new)*: Indexed on `scope_key` (`unique`) and `window_expires_at` (`TTL`) for multi-instance atomic counters.
- `passkey_credentials` *(new)*: Indexed on `credential_id` (`unique`) and `user_id`.
- `auth_audit_logs` *(new)*: Indexed on `(user_id, created_at DESC)`, `(action, created_at DESC)`, and `created_at` (explicitly documented as non-immutable application audit collection).

---

## 3. Backward Compatibility & Security Boundaries
- Existing active `bcrypt` accounts authenticate normally and migrate safely to `argon2id` upon login (`ADR-009`).
- Legacy routes (`/auth/login`, `/auth/register`, `/auth/me`, `/user/profile`, etc.) retain exact paths, JSON fields expected by existing callers (`access_token`, `user`), and OpenAPI contract compliance (`test_openapi_contract.py`), with new `/api/v1/auth/*` and `/auth/*` capabilities rolled out additively.
- `SEC-001` external Google OAuth credential rotation remains an operational deployment gate controlled outside code (`SEC_001_OAUTH_ROTATED`).
