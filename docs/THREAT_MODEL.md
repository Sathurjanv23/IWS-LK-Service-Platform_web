# 12 | Threat model and privacy requirements

**Status:** Verified baseline DevSecOps register + FEAT-004 identity threat model ([FEAT_004_AUTH_THREAT_MODEL.md](./FEAT_004_AUTH_THREAT_MODEL.md)).

## Verified Trust Boundaries & Assets
- **Boundaries:** Untrusted browser SPA (`frontend/`) -> API Middleware (`CorrelationMiddleware`, `SecurityHeadersMiddleware`, CORS, CSRF defense, RFC-9457 redaction) -> FastAPI Modular Monolith (`auth`, session, MFA, WebAuthn, business modules) -> MongoDB (`iws_db`: `users`, `auth_sessions`, `auth_tokens`, `auth_rate_limits`, `passkey_credentials`, `auth_audit_logs`) + confined local storage (`backend/uploads/`) + external SMTP / Google OAuth OIDC / optional Ollama + Docker private bridge (`iws-internal`).
- **Additional Controls Verified in FEAT-002 & FEAT-003:** Production fail-fast config (`EnterpriseSettings`), automatic secret/OTP/Bearer log redaction & CR/LF injection prevention (`test_logging_and_correlation.py`), 500 error internal-stack redaction (`test_exception_handling.py`), non-root containers + unexposed MongoDB port in `docker-compose.yml`, Gitleaks `v8.24.2` tree/diff scanning, Bandit SAST (`0` issues), `pip-audit` & `npm audit` SCA policy gate (`0` npm advisories), Trivy `v0.77.0` IaC & container scanning, CycloneDX/SPDX SBOMs with SHA-256 provenance, and OWASP ZAP DAST (`0` High alerts).
- **Sensitive Assets:** User credentials (`Argon2id` / legacy `bcrypt` hashes, encrypted TOTP secrets, recovery code digests, WebAuthn public keys, OTP HMAC hashes), JWT/MFA/OAuth signing & encryption keys, opaque refresh token digests, Google OAuth credentials, private uploaded files (`uploads/private/`), chat messages, admin & authentication audit logs.

## STRIDE Threat Register (Baseline Evidence)
| ID | Category | Asset / Boundary | Verified Control / Status | Residual Risk & Next Target |
| --- | --- | --- | --- | --- |
| THR-001 | Information Disclosure (Credentials) | `.github/workflows/ci.yml` Google OAuth | Removed plaintext credentials in Inc 002; test placeholders only | **Production BLOCKED** until owner rotates exposed Google OAuth secret |
| THR-002 | Elevation / Disclosure (Files) | `backend/uploads/` | Replaced public `StaticFiles` with auth + resource checks + symlink/traversal confinement (`test_file_access_security.py`) | Add private S3 + AV malware scan in FEAT-007/009 |
| THR-003 | Spoofing / Session Hijacking | JWT & Session Auth (`auth.py`, `config.py`) | FEAT-001/003 baseline (`60m` TTL, `iss`/`iat`/`require_exp`, >=32 char key); targeted by FEAT-004 (`PyJWT`, `15m` access tokens, stateful refresh rotation, cookies, CSRF, MFA, passkeys) | Implemented incrementally in **FEAT-004 Tasks `009`–`051`** (see `FEAT_004_AUTH_THREAT_MODEL.md`) |
| THR-004 | Cross-Origin Abuse | CORS & Cookies (`app_factory.py`) | Explicit origins (`ALLOWED_ORIGINS`), methods, headers; wildcard `*` rejected | Add explicit Origin + CSRF defense for cookie endpoints in **FEAT-004 Task `026`** |
| THR-005 | Unsafe Deserialization | ML `.joblib` loading (`inference.py`) | `_safe_load_joblib` confines loads to `ARTIFACTS_DIR` without symlinks (`test_ml_smoke.py`) | Add SHA-256 manifest verification in FEAT-017 |
| THR-006 | Cross-Tenant Leak | Multi-tenant isolation | No tenant model implemented yet | Must implement tenant scoping & BOLA tests in FEAT-006 |
| THR-007 | Financial Tampering | Payments & ledger | No payment integration implemented yet | Must implement signed webhooks, idempotency & ledger in FEAT-014 |
| THR-008 | Credential, MFA, OAuth & Reset Abuse | Identity Subsystem (`AUTH-THR-01`..`14`) | Detailed 14-threat matrix, controls & automated test mapping defined in `FEAT_004_AUTH_THREAT_MODEL.md` | Verified per-task across **FEAT-004 Tasks `004`–`059`** |
