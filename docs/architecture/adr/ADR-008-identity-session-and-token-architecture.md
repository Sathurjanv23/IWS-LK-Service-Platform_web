# ADR-008: Identity Module Boundaries, JWT Migration, and Stateful Session Architecture

- **Status:** Proposed (FEAT-004 Tasks `004`–`024`)
- **Context:** The baseline authentication implementation relies on `python-jose==3.5.0` (`PYSEC-2026-4298` + transitive `ecdsa==0.19.2` `PYSEC-2026-1325`), stateless `60`-minute JWT access tokens without session revocation, missing `aud`/`jti`/`nbf`/`token_use` validation, and direct MongoDB access inside FastAPI route handlers.
- **Decision:**
  1. **Keep Identity inside the Modular Monolith:** Extend `backend/app/modules/identity/` with pure domain models, repository/security protocol ports, and application use cases while keeping MongoDB/PyJWT/cryptographic adapters in `app/infrastructure/` and shared composition in `app/bootstrap/`. Do not deploy Keycloak or a separate identity microservice during FEAT-004.
  2. **Migrate JWT to `PyJWT[crypto]`:** Replace all `jose` imports with PyJWT using an explicit symmetric signing allowlist (`HS256`/`HS384`/`HS512`), validated `iss`, `aud`, `sub`, `jti`, `iat`, `nbf`, `exp`, and `token_use` claims, plus signing-key rotation via `kid` and a secondary verification key setting.
  3. **Short-Lived Access Tokens (`15m` default) + Stateful Refresh Families:** Reduce default access token lifetime to `15` minutes without embedding secrets or PII, and back authentication with `auth_sessions` storing HMAC-SHA256 digests of 256-bit CSPRNG opaque refresh tokens (`family_id`, `idle_expires_at`, `absolute_expires_at`, atomic single-use rotation, reuse detection revoking the token family, and immediate revocation on logout, password reset, and account suspension).
  4. **Authoritative Server State:** Protected endpoints continue loading current account status/role from MongoDB (paired with `sid` session validity checks) rather than trusting stale JWT claims alone.
- **Alternatives Considered:**
  - Adopting external Keycloak/Auth0 immediately: rejected in `FEAT-004` to avoid premature distributed infrastructure, dual-database drift, and breaking existing MongoDB user IDs.
  - Continuing stateless long-lived JWTs with an in-memory blocklist: rejected because revocation fails across multiple backend workers and container restarts.
- **Consequences & Limitations:** Stateful refresh requires MongoDB availability at token issuance/refresh/revocation. Access tokens retain up to a bounded lifetime window unless middleware performs a session status lookup on sensitive routes; both are explicitly documented and tested.
- **Reversal Conditions:** If future horizontal scale requires external OIDC federation or dedicated identity service extraction (`FEAT-024`), pure application ports in `app/modules/identity/repositories.py` decouple storage/token adapters cleanly.
