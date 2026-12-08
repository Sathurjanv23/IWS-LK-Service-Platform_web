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
  - **CI Note:** GitHub Actions `ubuntu-latest` also lacks a MongoDB service container in `.github/workflows/ci.yml`, which explains why `pytest` fails/times out in CI when tests hit unmocked `MongoClient` collections.

## Untested Scenarios & Gaps
- Tests that hit `ai_predictions_collection` or other unmocked collections require `mongomock` or a MongoDB service container.
- No frontend unit/component tests or E2E tests.
- No multi-tenant isolation tests (multi-tenancy not yet implemented).
- No payment webhook replay / idempotency tests (payments not yet implemented).
