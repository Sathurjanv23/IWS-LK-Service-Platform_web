# FEAT-004 Baseline & Security Preflight Report

**Preflight Date:** 2026-12-09  
**Verified `origin/main` SHA:** `462fca1a52484c467365271c3fb51df664d3b16e` (`Merge pull request #97 from Sathurjanv23/dependabot/npm_and_yarn/frontend/frontend-minor-patch-12718fa5b3`)  
**Open Pull Requests at Baseline Start:** `0` (`#97` merged cleanly `2026-12-09T13:44:57Z`)

---

## 1. Confirmed `origin/main` CI/CD Verification (`462fca1a`)
All six GitHub Actions jobs succeeded on `origin/main` (`462fca1a`):

| Workflow / Job | Run ID | Status | Verified Output |
| --- | --- | --- | --- |
| `Secret Scanning Gate` (`security.yml`) | `48315764323` | **SUCCESS** | Redacted self-test & working tree scan passed (`0` tracked matches) |
| `SCA Dependency Security Gate` (`security.yml`) | `48315764323` | **SUCCESS** | `0` npm vulns (prod/full); Python exceptions active (`PENDING_OWNER_APPROVAL`, exp `2027-03-31`) |
| `Backend CI (FastAPI & Pytest)` (`ci.yml`) | `48315764388` | **SUCCESS** | Ruff `All checks passed!`, Mypy `58` files `0`, Bandit `0`, Contracts `7 passed`, Pytest **`120 passed, 10 warnings (14.28s)`**, **`61.53%`** coverage (>= `60.0%`) |
| `Frontend CI (React, Vite & Lint)` (`ci.yml`) | `48315764388` | **SUCCESS** | `5/5` unit tests (`100.00%` line / `97.22%` branch / `94.74%` func), `eslint . --max-warnings 0` clean, Vite build `3.05s` |
| `E2E Browser Tests (Playwright)` (`ci.yml`) | `48315764388` | **SUCCESS** | **`3 passed (4.8s)`** against live FastAPI + `mongo:7` + Vite preview |
| `Container Build & Runtime Gate` (`container.yml`) | `48315764078` | **SUCCESS** | Docker builds, non-root runtime verification, Trivy CVEs/IaC, SBOM + SHA-256 checksums, OWASP ZAP DAST passed |

---

## 2. Local Baseline Checks (Windows Host, Synchronized to `462fca1a`)

| Check | Local Outcome | Notes / Host Constraints |
| --- | --- | --- |
| `scripts/run-secret-scan.py --self-test && scripts/run-secret-scan.py` | **PASS** | `0` tracked secret patterns |
| `python -m ruff check <CI scope>` | **PASS** | `All checks passed!` across modular backend & structured tests |
| `python -m pytest` (non-Mongo subset: `unit`, `contract`, `security`, `architecture`, auth/ML/files tests) | **75 passed, 1 warning (9.59s)** | Isolated non-Mongo subset passes; `tests/integration` requires live `mongo:7` in CI (verified `120/120` in `48315764388`) |
| `python -m bandit -c pyproject.toml -r app main.py` | **PASS** | `0` issues across `7,055` LOC (`0` `#nosec` skipped lines) |
| `python -m pip check` | **PASS** | `No broken requirements found.` |
| `scripts/run-sca-audit.py` | **PASS** | `0` npm vulns; `3` Python findings (`2x ecdsa:PYSEC-2026-1325`, `python-jose:PYSEC-2026-4298`), `0` unapproved, `95` local venv pkgs |
| Frontend `npm run test:coverage` & `npm run lint` | **PASS** | `5/5` pass (`100.00%` line / `93.75%` branch / `80.00%` func on local Node 24); `0` ESLint errors/warnings |
| Frontend `npm audit` & `npm audit --omit=dev` | **PASS** | `0` vulnerabilities |
| `docker compose config --quiet` | **PASS** | Validated cleanly (exit `0`) |
| `python -m mypy` & `npm run build` (native Windows) | **HOST POLICY BLOCKED** | Windows Application Control blocks native `mypy==2.4.1` compiled `internal` `.pyd` and `@rolldown/binding-win32-x64-msvc.node` locally; Linux CI verifies both (`58` Mypy files clean, Vite `3.05s`) |

---

## 3. Existing Authentication, Database & Dependency Audit Findings

### 3.1 Existing Authentication Architecture (`backend/app/`)
- **JWT Stack (`app/utils/auth.py`):** Uses `python-jose[cryptography]==3.5.0` (pulls transitive `ecdsa==0.19.2`); access tokens expire in `60` minutes (`ACCESS_TOKEN_EXPIRE_MINUTES=60`); includes `sub`, `email`, `role`, `iss`, `iat`, `exp`, **but lacks** `aud`, `jti`, `nbf`, `token_use`, signing-key rotation (`kid`), and session/revocation checks.
- **Password Stack (`app/utils/auth.py`, `app/schemas/user_schema.py`):** Uses `passlib[bcrypt]==1.9.6` + `bcrypt==4.3.0`; both `hash_password` and `verify_password` still strip whitespace and slice Python `str` `[:72]` when `len(encode('utf-8')) > 72` (**`SEC-005`**), creating prefix collisions for long/multi-byte passwords.
- **Auth Endpoints (`app/routes/auth_routes.py`, `app/services/otp_auth_service.py`, `app/routes/user_routes.py`):**
  - Legacy direct DB coupling to `users_collection` & `tokens_collection`; `IdentityProfileService` only covers `/api/v1/user/profile` while `/auth/*` & `/user/change-password` remain un-migrated.
  - Magic-link (`magic`), password reset (`reset`), and `admin_invite` tokens store **plaintext raw tokens** in MongoDB `tokens_collection` and use non-atomic `find_one` + `delete_one`.
  - User `/auth/login` lacks rate limiting & failed-attempt account lockout (only `/auth/admin/login` tracks `failed_login_attempts` >= 5 non-atomically).
  - `/auth/google/*` lacks `state`, `nonce`, PKCE, OIDC ID-token verification, and account-linking confirmation, and redirects with `?token=<jwt>` in URL query parameters (`auth_routes.py:523`).
  - No stateful sessions, opaque refresh token rotation/reuse detection, HttpOnly refresh cookies, CSRF protection, TOTP MFA, recovery codes, or WebAuthn passkeys exist yet.
- **Frontend (`frontend/src/`):** `App.jsx`, `Login.jsx`, and `api.js` persist the bearer token and user JSON directly in `localStorage` (`token`, `user`), extract `?token=` from URL search params on `/login`, and have no centralized `AuthContext`, silent refresh flow, MFA UI, passkey UI, or device-session management.

### 3.2 Existing MongoDB User & Token Schema / Indexes (`app/infrastructure/database/mongo.py`)
- `users`: indexes on `email` (`unique=True`), `role`, `status`, `(district, town)`, `average_rating`. Existing records retain `_id` (ObjectId), `role`, `status`, `email_verified`, `password`, and profile fields.
- `tokens`: indexes on `token` (`unique=True`), `email`, `expires_at` (`expireAfterSeconds=0` TTL).
- `audit_log`: present without structured identity event indexes.
- `auth_sessions`, `auth_tokens`, `auth_rate_limits`, `passkey_credentials`, `auth_audit_logs`: **do not exist yet**; will be introduced additively without dropping existing data.

### 3.3 Security Findings & Advisories Verified at FEAT-004 Entry
- **`SEC-001` (Critical — Rotation Pending):** Exposed pre-PR#2 Google OAuth secret rotation by repository owner remains unconfirmed; production deployment stays blocked until owner rotates and verifies `SEC_001_OAUTH_ROTATED`.
- **`SEC-005` (Low — Open for Tasks `013`–`016`):** Silent 72-byte bcrypt truncation in `app/utils/auth.py` to be replaced with Argon2id + safe legacy bcrypt migration.
- **`PYSEC-2026-4298` (`python-jose==3.5.0`) & `PYSEC-2026-1325` (`ecdsa==0.19.2`):** Active `PENDING_OWNER_APPROVAL` exceptions in `docs/devsecops/security-exceptions.json` (exp `2027-03-31`); targeted for removal in Task `009` upon PyJWT migration verification.
- **`ZAP 90003` (Medium — Backend Swagger UI `/docs` SRI):** `cdn.jsdelivr.net` Swagger assets lack SRI attributes (`Container Build & Runtime Gate` allows Medium alerts while failing on High); retained as documented non-auth configuration item unless addressed explicitly.
