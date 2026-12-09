# FEAT-003 Security Remediation & Findings Report

| Finding ID | Category | Remediation Applied in FEAT-003 | Current Status |
| --- | --- | --- | --- |
| `SEC-001` | Historical Google OAuth credential exposure | Replaced regex scan with SHA-256 verified Gitleaks v8.24.2 + redacted historical inventory + added explicit `SEC_001_OAUTH_ROTATED` block in `deploy-staging.yml` & `release.yml` | **PENDING OWNER ROTATION — PRODUCTION BLOCKED** |
| `SEC-005` | Legacy `bcrypt` 72-byte password handling | Tracked in `SECURITY.md` & `SECURITY_EXCEPTION_REGISTER.md` for `FEAT-004` | **OPEN (Assigned FEAT-004)** |
| `SEC-006` | Frontend dependency vulnerabilities | Resolved all 11 npm devDependency advisories cleanly (`npm audit`: `0` prod, `0` dev, `0` in `e2e/`) | **REMEDIATED** |
| Python CVEs | `pip-audit` 24 baseline vulnerabilities | Upgraded `fastapi`, `starlette`, `python-multipart`, `pymongo`, `python-dotenv`, `requests`, `pytest`, `pip >= 26.2`; `2` upstream unfixed (`python-jose==3.5.0` `PYSEC-2026-4298`, `ecdsa==0.19.2` `PYSEC-2026-1325`) isolated by `HS256`-only allowlist until `2027-03-31` | **20 REMEDIATED / 2 TIME-BOUND EXCEPTIONS (`PENDING_OWNER_APPROVAL`)** |
| `CVE-2025-47273` (`setuptools@70.3.0`) | Backend container High finding (`pip 26.3` vendored CycloneDX SBOM metadata) | Identified exact origin in `/usr/local/lib/python3.12/site-packages/pip/_vendor/bom.cdx.json` & `vendor.txt`; updated `backend/Dockerfile` (`PR #69`) to uninstall build-time `setuptools` & `pip` from runtime layers -> Trivy `trivy-backend-report.json` now `0` HIGH/CRITICAL | **REMEDIATED** |
| `Bandit B110` | Silent exception swallowing in `user_routes.py` | Extracted `_delete_old_profile_photo` with `logger.warning` | **REMEDIATED (`0` Bandit issues)** |
| Container IaC & OS CVEs | `DS-0002`, Alpine `brotli-libs`/`libssl3`/`libcrypto3` | Added explicit `USER 101`, `apk upgrade --no-cache`, `apt-get upgrade`, non-root `USER appuser` | **REMEDIATED (`0` Trivy findings)** |
| DAST `ZAP 20020/10036` | Frontend Nginx 1.27 version disclosure | Upgraded to `nginxinc/nginx-unprivileged:1.31.7-alpine` + `server_tokens off;` + `Permissions-Policy` (`PR #59`) | **REMEDIATED (`0` High alerts)** |
| DAST `ZAP 10038/10020` | Missing CSP (`10038`) & Anti-Clickjacking (`10020`) headers | Added compatible CSP to `frontend/nginx.conf` (`PR #70`) + `SecurityHeadersMiddleware` to `app/api/middleware/security_headers.py` (`PR #71`) with SHA-256 script hash on `/docs`; ZAP Mediums dropped `4 -> 1` | **REMEDIATED (`0` FE Med; `1` BE Med `90003` Swagger CDN SRI external limitation)** |
