# FEAT-001 Security Remediation Report

**Audit Scope:** OWASP ASVS / Top 10 / API Security Top 10 against commit `da1a407e347ed29621d7f62df91dcda4fe9a0643` through `feat/001-closure-10-final-verification`.

## Remediation Matrix
| ID | Severity | Finding | Remediation Applied | Regression Test | Status |
| --- | --- | --- | --- | --- | --- |
| `SEC-001` | **Critical** | Plaintext Google OAuth credentials in `.github/workflows/ci.yml` & hardcoded Client ID in `test_auth_flow.py` | Removed plaintext secrets from CI workflow and test assertions; added `secret-scan` CI gate | `Secret Scanning Gate` + `test_google_oauth_url` | **Code Remediated / Owner Rotation Pending (PROD BLOCKED)** |
| `SEC-002` | **High** | Public `/uploads` `StaticFiles` mount in `backend/main.py` | Replaced with authenticated `/uploads/profile-photos/{filename}` + resource-authorized `/uploads/private/{file_id}`, symlink/traversal confinement, `nosniff`, and bearer blob fetch in `Profile.jsx` | `test_file_access_security.py` (4/4) | **Remediated & Verified** |
| `SEC-003` | **Medium** | 24h JWT default (`1440m`), weak `SECRET_KEY` check, missing `iss`/`iat`/`require_exp` | Set default `ACCESS_TOKEN_EXPIRE_MINUTES=60`, enforced `SECRET_KEY >= 32` chars & algorithm allowlist, added `iss`/`iat`/`require_exp` | `test_api_security_baseline.py` (4/4) | **Remediated (Baseline)** |
| `SEC-004` | **Low** | Broad `allow_methods=["*"]` & `allow_headers=["*"]` CORS config | Explicit method/header allowlists + banned wildcard `*` in `ALLOWED_ORIGINS` | `test_api_security_baseline.py` | **Remediated & Verified** |
| `SEC-005` | **Low** | Bcrypt 72-byte password truncation in `auth.py` | Documented; migration to Argon2id assigned to FEAT-004 | N/A | **Open (Target: FEAT-004)** |
| `SEC-006` | **High (Deps)** | `npm audit`: 20 vulnerabilities (2 critical, 15 high, 2 moderate, 1 low) | Captured in audit; dependency upgrades assigned to FEAT-003 | `npm audit --json` | **Open (Target: FEAT-003)** |

## Owner-Required Credential Rotation Procedure (`SEC-001`)
1. Open Google Cloud Console -> APIs & Services -> Credentials.
2. Revoke/delete the exposed OAuth 2.0 Client Secret associated with the legacy workflow and generate a new secret.
3. Update deployment environment variables / GitHub Actions Secrets (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`); never commit real credentials to tracked files.
4. Confirm whether Git history rewrite (`git filter-repo`) is required before public release (requires explicit owner approval).
