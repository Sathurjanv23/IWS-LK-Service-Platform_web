# 01 | Current project audit

**Status:** Verified baseline (FEAT-001).

## Purpose and evidence status
- **Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`
- **Baseline Commit SHA:** `da1a407e347ed29621d7f62df91dcda4fe9a0643`
- **Default Branch:** `main` (up to date with `origin/main`)
- **Working Tree:** Untracked artifact ` \357\201\274 Out-File ` in inner repo; `docs/` at workspace root.

## Confirmed Architecture
- **Backend:** Python 3.12 + FastAPI `0.115.12` + PyMongo `4.12.1` (MongoDB) + `scikit-learn` `1.6.1` + `slowapi` `0.1.9` (`IWS-LK-Service-Platform_web/backend/main.py`).
- **Frontend:** React `19.2.5` + Vite `8.0.9` + Tailwind CSS `4.2.4` + React Router `7.14.2` + Axios `1.15.2` + Firebase `12.12.1` (`IWS-LK-Service-Platform_web/frontend/package.json`).
- **CI/CD:** GitHub Actions (`.github/workflows/ci.yml`) running `pytest -p no:cacheprovider -v` and `npm run build`.
- **Database:** MongoDB with 12 collections (`users`, `tasks`, `applications`, `notifications`, `messages`, `reviews`, `tokens`, `invoices`, `job_otps`, `ai_predictions`, `emergency_requests`, `audit_log`) defined in `backend/app/database.py`.

## Audit Evidence Record
| Area | Status | Evidence |
| --- | --- | --- |
| Repository and architecture | Confirmed | Modular FastAPI monolith + React SPA; SHA `da1a407e347ed29621d7f62df91dcda4fe9a0643` |
| Frontend and backend | Confirmed | 12 backend route modules (`backend/app/routes/*.py`); 17 frontend pages (`frontend/src/pages/*.jsx`) |
| Database and security | Confirmed with findings | MongoDB indexes in `backend/app/database.py`; security findings logged in `SECURITY_AUDIT.md` |
| AI and integrations | Confirmed | `backend/app/ml/` with 5 `.joblib` artifacts, `model_metadata.json`, and optional Ollama |
| CI/CD and deployment | Confirmed with findings | `.github/workflows/ci.yml` present; hardcoded OAuth credentials in CI env |

## Notable Issues Identified
1. **Case-sensitive import risk:** `frontend/src/App.jsx` imports `./pages/AdminDashboard`, whereas the file on disk is `frontend/src/pages/adminDashboard.jsx` (will fail on Linux CI/builds).
2. **Hardcoded OAuth secrets in CI:** `.github/workflows/ci.yml` lines 40–41 contain plaintext `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
3. **No multi-tenancy / organization model:** All users, tasks, and applications are flat; no tenant/organization isolation exists yet.
4. **No real payment gateway or ledger:** `invoices_collection` exists for digital invoices, but no payment provider integration or double-entry ledger is implemented.
