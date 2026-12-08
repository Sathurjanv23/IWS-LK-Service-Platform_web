# FEAT-001 Security Remediation Report

**Audit Scope:** OWASP ASVS / Top 10 / API Security Top 10 against baseline `da1a407` through merged `main` `fa676a1856380a052d137f316dd984897a7a7d3b`.

## Remediation Matrix
| ID | Severity | Finding | Remediation Applied | Regression Test | Status |
| --- | --- | --- | --- | --- | --- |
| `SEC-001` | **Critical** | Plaintext Google OAuth credentials in `.github/workflows/ci.yml` & hardcoded Client ID in `test_auth_flow.py` | Removed plaintext secrets from CI workflow and test assertions; added `secret-scan` CI gate | `Secret Scanning Gate` + `test_google_oauth_url` | **Code Remediated / Owner Rotation Pending (PROD BLOCKED)** |
| `SEC-002` | **High** | Public `/uploads` `StaticFiles` mount in `backend/main.py` | Replaced with authenticated `/uploads/profile-photos/{filename}` + resource-authorized `/uploads/private/{file_id}`, symlink/traversal confinement, `nosniff`, and bearer blob fetch in `Profile.jsx` | `test_file_access_security.py` (4/4) | **Remediated & Verified** |
| `SEC-003` | **Medium** | 24h JWT default (`1440m`), weak `SECRET_KEY` check, missing `iss`/`iat`/`require_exp` | Set default `ACCESS_TOKEN_EXPIRE_MINUTES=60`, enforced `SECRET_KEY >= 32` chars & algorithm allowlist, added `iss`/`iat`/`require_exp` | `test_api_security_baseline.py` (4/4) | **Remediated (Baseline)** |
| `SEC-004` | **Low** | Broad `allow_methods=["*"]` & `allow_headers=["*"]` CORS config | Explicit method/header allowlists + banned wildcard `*` in `ALLOWED_ORIGINS` | `test_api_security_baseline.py` | **Remediated & Verified** |
| `SEC-005` | **Low** | Bcrypt 72-byte password truncation in `backend/app/utils/auth.py` | Documented; migration to Argon2id assigned to `FEAT-004` | N/A | **Open (Target: FEAT-004)** |
| `SEC-006` | **High (Deps)** | `npm audit`: 20 total advisories (9 prod, 11 dev) | Triaged below; upgrade without `--force` assigned to `FEAT-003` | `npm audit --json` | **Open (Target: FEAT-003)** |

## Dependency Vulnerability Triage (`SEC-006` — `frontend/package-lock.json`)
- **Production Dependencies (`npm audit --omit=dev --json` — 9 total: 1 critical, 7 high, 1 moderate):**
  - **Direct (`2`):** `react-router-dom` (`7.0.0-pre.0 - 7.14.2`, high via `react-router`, fix available), `axios` (`1.0.0 - 1.19.0`, high; note `frontend/src/services/api.js` currently uses native `fetch`, so `axios` is unused at runtime — candidate for removal or upgrade).
  - **Transitive (`7`):** `websocket-driver` (`<=0.8.2`, **critical**, via `firebase`), `@grpc/grpc-js` (`<=1.13.5`, high, via `firebase`), `protobufjs` (`<=7.6.4`, high) & `@protobufjs/utf8` (`<=1.1.0`, moderate, via `firebase`), `follow-redirects` (`1.16.0 - 1.16.1`, high) & `form-data` (`4.0.0 - 4.0.5`, high, via `axios`), `react-router` (`6.0.0 - 7.18.4`, high, via `react-router-dom`). All report `fixAvailable: true`.
- **Dev-Only Dependencies (`11` total: 1 critical, 8 high, 1 moderate, 1 low):** `cross-spawn` (**critical**, build/CLI tooling only), `vite` (direct), `@babel/core` (direct), `postcss`, `source-map-js`, `browserslist`, `baseline-browser-mapping`, `brace-expansion`, `js-yaml`, `nanoid`, `zod`. Not shipped in production static bundle (`dist/`), low runtime exploitability.
- **Required Remediation (`FEAT-003`):** Remove unused `axios` if unreferenced across `src/`, upgrade `react-router-dom` and `firebase` (or remove unused `firebase` dependency if unreferenced) and `vite` cleanly with lockfile verification, and add `npm audit --omit=dev` gating without `--force`.

## Owner-Required Credential Rotation Procedure (`SEC-001`)
1. Open Google Cloud Console -> APIs & Services -> Credentials.
2. Revoke/delete the exposed OAuth 2.0 Client Secret associated with the legacy CI workflow and generate a new secret.
3. Configure deployment secrets / GitHub Actions Secrets (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`); never commit real credentials to tracked files.
4. Confirm whether Git history rewrite (`git filter-repo`) is desired prior to public release.
