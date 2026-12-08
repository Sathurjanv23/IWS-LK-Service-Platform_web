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

## Notable Issues Identified & Baseline Remediation Progress
1. **Case-sensitive import risk (`BUILD-001`):** `frontend/src/App.jsx` imported `./pages/AdminDashboard` while disk had `adminDashboard.jsx`. **Remediated in Inc 004** via `git mv`.
2. **Hardcoded OAuth secrets in CI (`SEC-001`):** `.github/workflows/ci.yml` lines 40–41 had plaintext OAuth credentials. **Removed from tracked files in Inc 002** (`test_auth_flow.py` also cleaned in Inc 006); **owner rotation remains a production blocker.**
3. **Public `/uploads` mount (`SEC-002`):** **Remediated in Inc 005** with authenticated `/uploads/profile-photos/{filename}`, resource-authorized `/uploads/private/{file_id}`, and `Profile.jsx` bearer blob fetch.
4. **JWT/CORS hardening (`SEC-003/004`):** **Remediated in Inc 006** (`ACCESS_TOKEN_EXPIRE_MINUTES=60`, `SECRET_KEY >= 32`, explicit CORS allowlists).
5. **No multi-tenancy or payment ledger yet:** Assigned to FEAT-006 and FEAT-014.
