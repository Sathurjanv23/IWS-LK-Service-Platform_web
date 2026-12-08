# 03 | Security audit and remediation plan

**Status:** Verified baseline findings (FEAT-001).

## Security Posture
Reviewed against OWASP ASVS, OWASP Top 10, and API Security Top 10. No intrusive production testing was performed.

## Verified Finding Register
| ID | Severity | Affected File / Line | Evidence | Impact | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| SEC-001 | **Critical** | `.github/workflows/ci.yml:40-41` | Plaintext Google OAuth client ID & secret committed in CI workflow (redacted) | Credential exposure in git history and CI logs | Removed plaintext credentials from `.github/workflows/ci.yml`; replaced with dummy test placeholders. **Production deployment remains BLOCKED until owner rotates Google OAuth secret in Google Cloud Console.** | Remediated in code / Rotation Pending |
| SEC-002 | **High** | `backend/main.py:85-160`, `backend/app/routes/user_routes.py:112-155`, `frontend/src/pages/Profile.jsx` | Replaced unauthenticated `/uploads` `StaticFiles` mount with authenticated `/uploads/profile-photos/{filename}` and resource-authorized `/uploads/private/{file_id}` endpoints; added symlink/path-traversal confinement, security headers (`X-Content-Type-Options: nosniff`), and authenticated blob loading in `Profile.jsx`. Object storage + malware scanning tracked for FEAT-007/009. | Unauthenticated public access to all uploaded files prevented | Verified (`test_file_access_security.py`) | Remediated |
| SEC-003 | **Medium** | `backend/app/config.py:73` | `ACCESS_TOKEN_EXPIRE_MINUTES` defaults to `1440` (24h); no refresh token rotation or revocation list | Long-lived compromised tokens cannot be revoked | Short-lived access tokens (15m) + rotating refresh tokens + revocation | Open |
| SEC-004 | **Medium** | `backend/main.py:77-83` | `CORSMiddleware` configured with `allow_methods=["*"]` and `allow_headers=["*"]` | Overly permissive CORS surface | Restrict `allow_methods` and `allow_headers` to explicit allowlists | Open |
| SEC-005 | **Low** | `backend/app/utils/auth.py:27-28` | Password silently truncated at 72 chars/bytes for bcrypt | Passwords >72 bytes collide on prefix | Enforce max length validation or migrate to Argon2id | Open |

## Security Acceptance Gates
- Anonymous, wrong-role, and cross-tenant users cannot read or mutate protected resources.
- No raw credentials, OTPs, tokens, NIC images, or confidential messages in logs or repository history.
- Negative security tests for replay, rate limits, malformed inputs, and upload validation.
