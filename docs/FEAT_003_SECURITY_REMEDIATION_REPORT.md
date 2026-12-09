# FEAT-003 Security Remediation & Findings Report

| Finding ID | Category | Remediation Applied in FEAT-003 | Current Status |
| --- | --- | --- | --- |
| `SEC-001` | Historical Google OAuth credential exposure | Replaced regex scan with SHA-256 verified Gitleaks v8.24.2 + redacted historical inventory + added explicit `SEC_001_OAUTH_ROTATED` block in `deploy-staging.yml` & `release.yml` | **PENDING OWNER ROTATION — PRODUCTION BLOCKED** |
| `SEC-005` | Legacy `bcrypt` 72-byte password handling | Tracked in `SECURITY.md` & `SECURITY_EXCEPTION_REGISTER.md` for `FEAT-004` | **OPEN (Assigned FEAT-004)** |
| `SEC-006` | Frontend dependency vulnerabilities | Resolved all 11 npm devDependency advisories cleanly (`npm audit`: `0` prod, `0` dev, `0` in `e2e/`) | **REMEDIATED** |
| Python CVEs | `pip-audit` 24 baseline vulnerabilities | Upgraded `fastapi`, `starlette`, `python-multipart`, `pymongo`, `python-dotenv`, `requests`, `pytest`, `pip >= 26.2`; `2` upstream unfixed (`python-jose`, `ecdsa`) time-bound to `2027-03-31` | **REMEDIATED / TIME-BOUND EXCEPTION** |
| `Bandit B110` | Silent exception swallowing in `user_routes.py` | Extracted `_delete_old_profile_photo` with `logger.warning` | **REMEDIATED** |
| Container IaC & OS CVEs | `DS-0002`, Alpine `brotli-libs`/`libssl3`/`libcrypto3`, Debian `setuptools` | Added explicit `USER 101`, `apk upgrade --no-cache`, `apt-get upgrade`, `setuptools>=78.1.1` | **REMEDIATED** |
| DAST `ZAP 20020/10036` | Frontend Nginx 1.27 version disclosure | Upgraded to `nginxinc/nginx-unprivileged:1.31.7-alpine` + `server_tokens off;` + `Permissions-Policy` | **REMEDIATED (`0` High alerts)** |
