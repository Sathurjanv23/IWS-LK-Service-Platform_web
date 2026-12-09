# Security Policy

## Reporting a Vulnerability

Please report security issues privately through GitHub Security Advisories or directly to the repository maintainer (`@Sathurjanv23`) rather than opening public issue threads with exploit details or secret material.

Never commit credentials, private keys, OAuth secrets, or unredacted user personal data into code, pull requests, issues, or logs.

## Supported Components

| Component | Path | Security Controls Enforced |
| --- | --- | --- |
| Backend API | `backend/` | Ruff, Mypy, Bandit SAST, `pip-audit` SCA, pytest security suite, non-root container (`UID 10001`) |
| Frontend Web | `frontend/` | ESLint (`--max-warnings 0`), `npm audit`, unprivileged Nginx `1.31.7-alpine` (`UID 101`, `server_tokens off`) |
| Containers & CI | `.github/workflows/`, `docker-compose.yml` | SHA-pinned Actions, Gitleaks v8.24.2, Trivy v0.77.0 IaC & image scans, CycloneDX/SPDX SBOMs, OWASP ZAP DAST |

## Active Known Risks & Operational Blockers

- **`SEC-001` (Production Deployment Blocker):** A Google OAuth client secret existed in pre-FEAT-001 Git history (`PR #2` removed it from the active working tree). **Production deployment remains blocked** until the repository owner confirms credential revocation/rotation in Google Cloud Console.
- **`SEC-005` (`FEAT-004`):** Legacy 72-byte `bcrypt` password-length normalization remains scheduled for identity hardening in `FEAT-004`.
- **`PYSEC-2026-4298` / `PYSEC-2026-1325` (`FEAT-004`):** Time-bound exception in `docs/devsecops/SECURITY_EXCEPTION_REGISTER.md` (expires `2027-03-31`); mitigated via `HS256`-only algorithm allowlist until `PyJWT` migration.
