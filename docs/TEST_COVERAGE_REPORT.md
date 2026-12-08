# 07 | Test coverage and quality gates

**Status:** Verified baseline (FEAT-001 Increment 003).

## Current Test Inventory
### Backend (`backend/tests/`)
49 tests collected across 7 test modules:
- `test_admin_auth.py` (4 tests)
- `test_ai_classification_and_pricing.py` (7 tests)
- `test_auth_flow.py`
- `test_available_tasks.py`
- `test_ml_and_lifecycle.py`
- `test_profile_and_myjobs.py`
- `test_profile_photo_and_roles.py`

### Frontend (`frontend/`)
- No unit/component test suite (Vitest / React Testing Library) or E2E suite (Playwright) is configured in `package.json`.
- Only `vite build` and `eslint .` scripts are present.

## Local Verification Results (Increment 003)
- **Python Environment:** `backend/.venv` (Python 3.12.10) with `backend/requirements.txt` installed cleanly.
- **Backend Pytest:** `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -v`
  - **Collected:** 49 items.
  - **Observed:** `test_admin_auth.py` (4/4 PASSED), `test_ai_classification_and_pricing.py` (6/7 PASSED; `test_api_endpoint_task_understanding` timed out after 60s waiting on `mongodb://localhost:27017` because no local MongoDB daemon is running and the endpoint writes to `ai_predictions_collection` without a `mongomock` fixture).
  - **ML & AI Suite (Inc 007):** `test_ml_smoke.py` (4/4 PASSED), `test_ai_classification_and_pricing.py` (8/8 PASSED), `test_ml_and_lifecycle.py` (12/12 PASSED) — 24/24 PASSED in 3.07s.
  - **Security & Auth Suite (Inc 005/006):** `test_api_security_baseline.py` (4/4 PASSED), `test_file_access_security.py` (4/4 PASSED), `test_auth_flow.py` (11/11 PASSED), `test_admin_auth.py` (4/4 PASSED) — 23/23 PASSED in 5.39s.
  - **CI Note:** GitHub Actions `ubuntu-latest` also lacks a MongoDB service container in `.github/workflows/ci.yml`, which causes unmocked DB integration tests (`test_available_tasks.py`, `test_profile_and_myjobs.py`, `test_profile_photo_and_roles.py`) to fail/timeout until Increment 009 fixes test isolation.

## Untested Scenarios & Gaps
- Tests that hit `ai_predictions_collection` or other unmocked collections require `mongomock` or a MongoDB service container.
- No frontend unit/component tests or E2E tests.
- No multi-tenant isolation tests (multi-tenancy not yet implemented).
- No payment webhook replay / idempotency tests (payments not yet implemented).
