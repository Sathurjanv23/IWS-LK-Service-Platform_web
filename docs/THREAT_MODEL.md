# 12 | Threat model and privacy requirements

**Status:** Verified baseline threat register (FEAT-001 Increment 008).

## Verified Trust Boundaries & Assets
- **Boundaries:** Untrusted browser SPA (`frontend/`) -> FastAPI Monolith (`backend/main.py`) -> MongoDB (`iws_db`) + local disk (`backend/uploads/`) + external SMTP / Google OAuth / optional Ollama LLM + GitHub Actions CI.
- **Sensitive Assets:** User credentials/OTP hashes, JWT signing secret, Google OAuth credentials, private uploaded files (`uploads/private/`), chat messages, admin audit logs.

## STRIDE Threat Register (Baseline Evidence)
| ID | Category | Asset / Boundary | Verified Control / Status | Residual Risk & Next Target |
| --- | --- | --- | --- | --- |
| THR-001 | Information Disclosure (Credentials) | `.github/workflows/ci.yml` Google OAuth | Removed plaintext credentials in Inc 002; test placeholders only | **Production BLOCKED** until owner rotates exposed Google OAuth secret |
| THR-002 | Elevation / Disclosure (Files) | `backend/uploads/` | Replaced public `StaticFiles` with auth + resource checks + symlink/traversal confinement (`test_file_access_security.py`) | Add private S3 + AV malware scan in FEAT-007/009 |
| THR-003 | Spoofing / Session Hijacking | JWT Auth (`auth.py`, `config.py`) | Default TTL reduced 24h -> 60m; `iss`/`iat`/`require_exp` validated; key >=32 chars (`test_api_security_baseline.py`) | Refresh token rotation, revocation & MFA in FEAT-004 |
| THR-004 | Cross-Origin Abuse | CORS (`main.py`) | Explicit origins (`ALLOWED_ORIGINS`), methods, headers; wildcard `*` rejected | Monitor production origin configuration in FEAT-003 |
| THR-005 | Unsafe Deserialization | ML `.joblib` loading (`inference.py`) | `_safe_load_joblib` confines loads to `ARTIFACTS_DIR` without symlinks (`test_ml_smoke.py`) | Add SHA-256 manifest verification in FEAT-017 |
| THR-006 | Cross-Tenant Leak | Multi-tenant isolation | No tenant model implemented yet | Must implement tenant scoping & BOLA tests in FEAT-006 |
| THR-007 | Financial Tampering | Payments & ledger | No payment integration implemented yet | Must implement signed webhooks, idempotency & ledger in FEAT-014 |
