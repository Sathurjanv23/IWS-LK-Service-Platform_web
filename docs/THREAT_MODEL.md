# 12 | Threat model and privacy requirements

**Status:** Verified post-FEAT-003 DevSecOps threat register.

## Verified Trust Boundaries & Assets
- **Boundaries:** Untrusted browser SPA (`frontend/`) -> API Middleware (`CorrelationMiddleware`, CORS, RFC-9457 redaction) -> FastAPI Modular Monolith -> MongoDB (`iws_db`) + confined local storage (`backend/uploads/`) + external SMTP / Google OAuth / optional Ollama + Docker private bridge (`iws-internal`).
- **Additional Controls Verified in FEAT-002 & FEAT-003:** Production fail-fast config (`EnterpriseSettings`), automatic secret/OTP/Bearer log redaction & CR/LF injection prevention (`test_logging_and_correlation.py`), 500 error internal-stack redaction (`test_exception_handling.py`), non-root containers + unexposed MongoDB port in `docker-compose.yml`, Gitleaks `v8.24.2` tree/diff scanning, Bandit SAST (`0` issues), `pip-audit` & `npm audit` SCA policy gate (`0` npm advisories), Trivy `v0.77.0` IaC & container scanning, CycloneDX/SPDX SBOMs with SHA-256 provenance, and OWASP ZAP DAST (`0` High alerts).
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
