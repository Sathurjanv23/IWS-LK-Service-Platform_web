# 03 | Security audit and remediation plan

**Status:** Verified baseline findings (FEAT-001).

## Security Posture
Reviewed against OWASP ASVS, OWASP Top 10, and API Security Top 10. No intrusive production testing was performed.

## Verified Finding Register
| ID | Severity | Affected File / Line | Evidence | Impact | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| SEC-001 | **Critical** | `.github/workflows/ci.yml:40-41` | Plaintext Google OAuth client ID & secret committed in CI workflow (redacted) | Credential exposure in git history and CI logs | Removed plaintext credentials from `.github/workflows/ci.yml`; replaced with dummy test placeholders. **Production deployment remains BLOCKED until owner rotates Google OAuth secret in Google Cloud Console.** | Remediated in code / Rotation Pending |
| SEC-002 | **High** | `backend/main.py:85-160`, `backend/app/routes/user_routes.py:112-155`, `frontend/src/pages/Profile.jsx` | Replaced unauthenticated `/uploads` `StaticFiles` mount with authenticated `/uploads/profile-photos/{filename}` and resource-authorized `/uploads/private/{file_id}` endpoints; added symlink/path-traversal confinement, security headers (`X-Content-Type-Options: nosniff`), and authenticated blob loading in `Profile.jsx`. Object storage + malware scanning tracked for FEAT-007/009. | Unauthenticated public access to all uploaded files prevented | Verified (`test_file_access_security.py`) | Remediated |
| SEC-003 | **Medium** | `backend/app/config.py:73-96`, `backend/app/utils/auth.py:41-90` | Reduced default `ACCESS_TOKEN_EXPIRE_MINUTES` from `1440` (24h) to `60` (1h), added `iss`/`iat` claims and `require_sub`/`require_exp` validation, enforced `SECRET_KEY` length (>=32 chars) and algorithm allowlist (`HS256`/`HS384`/`HS512`). Full refresh-token rotation & revocation remain in FEAT-004. | Reduced compromise window and weak-config risk | Verified (`test_api_security_baseline.py`) | Remediated (Baseline) |
| SEC-004 | **Low / Hardening** | `backend/main.py:77-88`, `backend/app/config.py:98-99` | Restricted `CORSMiddleware` `allow_methods` and `allow_headers` from `*` to explicit allowlists and blocked wildcard `*` in `ALLOWED_ORIGINS`. Note: `allow_origins` was already restricted to `settings.ALLOWED_ORIGINS`, so this is defense-in-depth hardening. | Tightened CORS policy surface | Verified (`test_api_security_baseline.py`) | Remediated |
| SEC-005 | **Low** | `backend/app/utils/auth.py:27-28` | Password silently truncated at 72 chars/bytes for bcrypt | Passwords >72 bytes collide on prefix | Enforce max length validation or migrate to Argon2id (`FEAT-004`) | Open (`FEAT-004`) |
| SEC-006 | **High / Medium** | `frontend/package-lock.json` | 11 baseline npm dev-dependency advisories (`vite`, etc.) reported post-FEAT-001/002 | Build/CI supply-chain risk | Resolved cleanly in FEAT-003 PR #40 (`npm audit`: `0` prod, `0` dev, `0` E2E advisories) enforced via `scripts/run-sca-audit.py` | **Remediated** |
| DEVSEC-001 | **Critical / High / Medium** | `frontend/Dockerfile`, `backend/Dockerfile`, `frontend/nginx.conf`, `backend/app/api/middleware/security_headers.py` | Container Trivy & OWASP ZAP DAST flagged Alpine OS CVEs, `DS-0002`, `nginx/1.27` banner leak, `pip 26.3` vendored `setuptools@70.3.0` (`CVE-2025-47273`), and missing CSP (`10038`) / anti-clickjacking (`10020`) headers | Vulnerable container layers, version disclosure, and missing HTTP security response headers | Patched OS upgrades, explicit `USER 101`, stripped build-time `pip`/`setuptools` in runtime (`0` Trivy CVEs), upgraded to `nginx-unprivileged:1.31.7-alpine` + `server_tokens off;` + CSP, added `SecurityHeadersMiddleware` (`0` High ZAP, `0` FE Med, `1` BE Med Swagger `90003` SRI limitation) | **Remediated** |

## Security Acceptance Gates
- Anonymous, wrong-role, and cross-tenant users cannot read or mutate protected resources.
- No raw credentials, OTPs, tokens, NIC images, or confidential messages in logs or repository history.
- Negative security tests for replay, rate limits, malformed inputs, and upload validation.
