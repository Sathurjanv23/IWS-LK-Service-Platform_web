# 07 | Test coverage and quality gates

**Status:** Verified baseline inventory (FEAT-001).

## Current Test Inventory
### Backend (`IWS-LK-Service-Platform_web/backend/tests/`)
7 test modules exist:
- `test_admin_auth.py`
- `test_ai_classification_and_pricing.py`
- `test_auth_flow.py`
- `test_available_tasks.py`
- `test_ml_and_lifecycle.py`
- `test_profile_and_myjobs.py`
- `test_profile_photo_and_roles.py`

### Frontend (`IWS-LK-Service-Platform_web/frontend/`)
- No unit/component test suite (Vitest / React Testing Library) or E2E suite (Playwright) is configured in `package.json`.
- Only `vite build` and `eslint .` scripts are present.

## Local Verification Results (Commit `da1a407e347ed29621d7f62df91dcda4fe9a0643`)
| Suite | Command | Result | Notes |
| --- | --- | --- | --- |
| Backend Pytest | `python -m pytest -p no:cacheprovider -v` | **4 collection errors** | Local Python environment missing `jose`, `slowapi`, `mongomock` (dependencies not installed locally; CI installs via `requirements.txt`) |
| Frontend Build & Lint | `npm run build; npm run lint` | **Not run (missing deps)** | `frontend/node_modules` not installed locally (`vite` / `eslint` not found) |

## Untested Scenarios & Gaps
- No frontend unit/component tests or E2E tests.
- No multi-tenant isolation tests (multi-tenancy not yet implemented).
- No payment webhook replay / idempotency tests (payments not yet implemented).
- No concurrency / race-condition tests for slot booking.
