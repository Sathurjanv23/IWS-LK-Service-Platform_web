# FEAT-001 Closure Plan

**Baseline Commit SHA:** `da1a407e347ed29621d7f62df91dcda4fe9a0643` (`origin/main`)  
**Repository Root:** `IWS-LK-Service-Platform_web` (`https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`)

## Planned Stacked Increments
| Increment | Branch | Base | Scope |
| --- | --- | --- | --- |
| 001 | `feat/001-closure-01-repository-foundation` | `main` | Reconcile `docs/` into Git repo, create closure plan & execution manifest |
| 002 | `feat/001-closure-02-credential-security` | `01` | Remediate `SEC-001` (plaintext Google OAuth in `.github/workflows/ci.yml`), add secret-scan gate |
| 003 | `feat/001-closure-03-backend-baseline` | `02` | Reproducible Python venv, run pytest, update `TEST_COVERAGE_REPORT.md` |
| 004 | `feat/001-closure-04-frontend-baseline` | `03` | `npm ci`, fix `AdminDashboard.jsx` casing (`BUILD-001`), run lint & build |
| 005 | `feat/001-closure-05-file-access-security` | `04` | Remediate `SEC-002` (private `/uploads` access control + regression tests) |
| 006 | `feat/001-closure-06-api-security-baseline` | `05` | Remediate `SEC-003` / `SEC-004` (JWT TTL, CORS allowlist, regression tests) |
| 007 | `feat/001-closure-07-ml-reliability-audit` | `06` | Audit 5 `.joblib` models, verify `urgency_macro_f1: 0.2342`, add ML smoke tests |
| 008 | `feat/001-closure-08-architecture-inventory` | `07` | Complete `API_INVENTORY.md`, `DATABASE_ARCHITECTURE.md`, `FEATURE_INVENTORY.md`, `THREAT_MODEL.md`, `MASTER_ROADMAP.md` |
| 009 | `feat/001-closure-09-ci-verification` | `08` | Verify and fix GitHub Actions CI pipeline for green cumulative run |
| 010 | `feat/001-closure-10-final-verification` | `09` | Final cumulative verification, closure reports, integration PR to `main` |

## Acceptance Criteria
- All 14+4 docs exist inside `IWS-LK-Service-Platform_web/docs/`.
- Plaintext credentials removed from tracked files; rotation documented as production blocker.
- Private file authorization verified with regression tests.
- Backend pytest and frontend lint/build pass locally and in CI.
- No unrelated business features introduced; no automatic PR merges.
