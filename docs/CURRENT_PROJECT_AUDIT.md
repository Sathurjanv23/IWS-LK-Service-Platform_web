# 01 | Current project audit

**Status:** Post-FEAT-005 verified enterprise modular monolith state (`PR #174`–`#203` merged into `main`).

## Purpose and evidence status
- **Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`
- **FEAT-001 Audit Baseline SHA:** `da1a407e347ed29621d7f62df91dcda4fe9a0643`
- **Current Verified `origin/main` SHA:** `09bc3b22839562c6944dfae687285730f56e4927` (`PR #203` merged `2026-12-26T03:15:36Z`)
- **Working Tree:** Local untracked `sca-report.json`/`sca-report.md` and `/docs/ai-prompts/` exclusion in `.gitignore` preserved uncommitted.

## Confirmed Architecture
- **Backend:** Python 3.12 + FastAPI modular monolith (`backend/main.py`, `app/bootstrap/app_factory.py`, `app/modules/{identity,jobs,authorization}/`, `PyJWT[crypto]`, `argon2-cffi`, PyMongo, `scikit-learn` `1.6.1`, `slowapi` `0.1.9`).
- **Frontend:** React + Vite + Tailwind CSS (`frontend/src/pages/*`, `AuthContext` `/auth/me/permissions` sync, `PermissionGate`, `<Forbidden />`, `AdminAuthorizationPanel`).
- **CI/CD:** Modular GitHub Actions (`ci.yml`, `security.yml`, `container.yml`) running `335` pytest (`85.60%` coverage), Ruff, Mypy (`107` files), Bandit (`0` issues), `25` FE unit tests + ESLint + Linux Vite build, `11` Playwright Chromium E2E tests, Gitleaks, SCA, and Trivy/SBOM/ZAP DAST.
- **Database:** MongoDB core collections plus FEAT-004 identity collections (`auth_sessions`, `auth_tokens`, `auth_audit_logs`, `webauthn_credentials`, `auth_rate_limits`, `auth_mfa_challenges`) and FEAT-005 authorization collections (`authz_role_grants`, `authz_audit_logs`, `authz_policy_meta`).

## Audit Evidence Record
| Area | Status | Evidence |
| --- | --- | --- |
| Repository and architecture | Confirmed | Modular FastAPI monolith + React SPA; SHA `da1a407e347ed29621d7f62df91dcda4fe9a0643` |
| Frontend and backend | Confirmed | 12 backend route modules (`backend/app/routes/*.py`); 17 frontend pages (`frontend/src/pages/*.jsx`) |
| Database and security | Confirmed with findings | MongoDB indexes in `backend/app/database.py`; security findings logged in `SECURITY_AUDIT.md` |
| AI and integrations | Confirmed | `backend/app/ml/` with 5 `.joblib` artifacts, `model_metadata.json`, and optional Ollama |
| CI/CD and deployment | Confirmed with findings | `.github/workflows/ci.yml` present; hardcoded OAuth credentials in CI env |

## Notable Issues Identified & Remediation Progress
1. **Case-sensitive import risk (`BUILD-001`):** `frontend/src/App.jsx` imported `./pages/AdminDashboard` while disk had `adminDashboard.jsx`. **Remediated in FEAT-001** via `git mv`.
2. **Hardcoded OAuth secrets in CI (`SEC-001`):** Removed from tracked files in FEAT-001; **owner rotation remains a production blocker.**
3. **Public `/uploads` mount (`SEC-002`):** **Remediated in FEAT-001** and unified under `AuthorizationPolicyEngine` (`FILE_PARTICIPANT`) in FEAT-005 (`PR #196`).
4. **Enterprise Identity & Auth (`SEC-003/004/005`):** **Remediated across FEAT-001–004** (`PyJWT`, `Argon2id`, `auth_sessions` rotation, `HttpOnly` cookies, CSRF, MFA TOTP, WebAuthn passkeys).
5. **Enterprise Authorization & RBAC (`FEAT-005`):** Centralized `AuthorizationPolicyEngine`, `BUSINESS` client parity, `admin_role` segregation, IDOR closures (`/tasks/{id}/invoice`, `/worker/jobs/{id}/dispute`, `/ai/trust-score/{id}`), AST zero-`require_roles` & route coverage gate, and `AdminAuthorizationPanel` UI **completed and merged (`PR #174`–`#203`)**.
6. **Multi-tenancy & payments:** `ScopeType.ORGANIZATION` fail-closed readiness implemented; organization workflows (`FEAT-006`) and payment ledgers (`FEAT-014`) remain cleanly scoped ahead.
