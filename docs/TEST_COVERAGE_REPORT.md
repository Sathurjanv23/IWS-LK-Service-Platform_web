# 07 | Test coverage and quality gates

**Status:** Verified baseline passing (FEAT-001 Increment 009).

## Local Verification Results (Increment 009)
| Suite | Command | Collected / Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| Backend Full Suite | `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -v` | **61 tests** (10 files) | **61 PASSED, 0 failed, 0 skipped** (7.76s) | Includes auth, admin auth, file access security, API security, ML smoke/lifecycle, tasks, profiles |
| Frontend ESLint | `npm run lint` | All `frontend/src/**` | **0 errors, 18 warnings** (exit 0) | Resolved all 10 inherited ESLint errors (`set-state-in-effect`, `no-dupe-keys`, `no-useless-escape`) |
| Frontend Prod Build | `npm run build` | `vite build` (1758 modules) | **PASSED** (1.90s) | Verified after `AdminDashboard.jsx` casing fix & ESLint fixes |
| Secret Scan | `git grep -nE "GOCSPX[-]..."` | Tracked files | **0 secret matches** | Gate added to `.github/workflows/ci.yml` |

## Retained ESLint Warnings (18 pre-existing, non-blocking)
- Unused variables/imports (`notifLoading`, `useEffect`, `navigate`, `errorMessage`, `aiGetWorkerRecommendations`, `t`, `verifyMagicLink`, `googleLoading`, `detailsTask`, `clearAuth`, `markJobComplete`, `applications`).
- Hook dependency array warnings (`LanguageContext.jsx:50`, `Profile.jsx:192`, `WorkerDashboard.jsx:119`) and `react-refresh/only-export-components` (`LanguageContext.jsx:60`). Left untouched to avoid unnecessary refactoring during FEAT-001.

## CI Pipeline Fixes Applied (`.github/workflows/ci.yml`)
1. Added `services: mongodb: image: mongo:7` on `backend-ci`.
2. Changed `pytest -p no:cacheprovider -v` -> `python -m pytest -p no:cacheprovider -v` (fixes `ModuleNotFoundError: No module named 'app'`).
3. Added `npm run lint` to `frontend-ci` and `secret-scan` job.
4. Enabled `pull_request` trigger on `feat/**` branches.
