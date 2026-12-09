# IWS.LK Dependency Compatibility Matrix

**Verified Revision:** PR `#92` (`40204def27b16835525178b30c989eee6d668c77`, stacked on PR `#89`–`#91` over `main` `f7890780`)  
**Policy Reference:** `docs/devsecops/DEPENDABOT_GOVERNANCE.md` & `docs/devsecops/DEPENDENCY_POLICY.md`

## 1. Platform Runtime & CI Baseline

| Component | Baseline Pinned Version | Source of Truth | Coordinated Upgrade Constraint |
| --- | --- | --- | --- |
| **Python Runtime** | `3.12` (`python:3.12-slim`) | `.python-version`, `backend/Dockerfile`, `ci.yml`, `security.yml`, `release.yml` | Python `3.13` blocked until `numpy` (> `1.26.4`) + ML `.joblib` stack & binary wheels are migrated together (PR `#77` deferred). |
| **Node.js Runtime** | `20` (`node:20-alpine`) | `.nvmrc`, `frontend/Dockerfile` (builder), `ci.yml`, `security.yml`, `release.yml` | Builder/CI aligned at Node `20` LTS. Coordinated Node `22`/`24` LTS migration evaluated separately (PR `#79` `node:26-alpine` deferred). |
| **Frontend Runtime Container** | `nginxinc/nginx-unprivileged:1.27-alpine` | `frontend/Dockerfile` | Unprivileged static runtime; no Node runtime shipped in production image. |
| **Database Engine (Test/Dev)** | `mongo:7` | `.github/workflows/ci.yml`, `container.yml`, `compose.yaml` | Integration & DAST container gates require live MongoDB 7 connectivity. |

## 2. Backend Runtime Dependencies (`backend/requirements.txt`)

| Package | Baseline (`main`) | Stabilized (`PR #90`) | PR `#84` Status | Compatibility & Security Notes |
| --- | --- | --- | --- | --- |
| `fastapi` | `0.166.0` | `0.166.0` | — | Starlette `1.10.0`; OpenAPI contract tests passing (`7 passed`). |
| `uvicorn[standard]` | `0.34.3` | **`0.55.0`** | — | Upgraded cleanly via PR `#90`. |
| `python-multipart` | `0.0.34` | `0.0.34` | — | Upload form parsing. |
| `pymongo` | `4.20.2` | `4.20.2` | — | Synchronous PyMongo driver; integration suite verified against `mongo:7`. |
| `python-jose[cryptography]` | `3.5.0` | `3.5.0` | — | **Exception `PYSEC-2026-4298` (`PENDING_OWNER_APPROVAL`, exp `2027-03-31`)**: `HS256`-only allowlist; PyJWT migration in `FEAT-004`. |
| `passlib[bcrypt]` | `1.7.4` | **`1.9.6`** | — | Upgraded via PR `#90`; resolves Python 3.13 `crypt` deprecation warning while keeping `bcrypt==4.0.1` API intact. |
| `bcrypt` | `4.0.1` | `4.0.1` | — | **Pinned (`SEC-005`)**: `bcrypt 5.x` (`#82`) breaks `passlib` 72-byte password handling; coordinated fix in `FEAT-004`. |
| `python-dotenv` | `1.2.4` | `1.2.4` | — | Environment configuration loader. |
| `pydantic[email]` | `2.11.7` | **`2.14.4`** | — | Upgraded cleanly via PR `#90`. |
| `email-validator` | `2.2.0` | **`2.4.0`** | — | Upgraded cleanly via PR `#90`. |
| `pillow` | `>=10.0.0` (13.0.0 in wheel) | `>=10.0.0` | **PR `#84` (`>=13.0.0`, 6/6 green)** | PR `#84` aligns requirement floor with verified `pillow==13.0.0` runtime cleanly without conflicting with `#90`. |
| `requests` | `2.34.2` | `2.34.2` | — | HTTP client for Ollama / OAuth token exchange. |
| `slowapi` | `0.1.9` | **`0.1.10`** | — | Upgraded cleanly via PR `#90`. |
| `scikit-learn` | `1.6.1` | `1.6.1` | — | **Pinned**: `.joblib` artifacts (`model_metadata.json`, `2.1.0-prod`) serialized under `1.6.1`; `1.9.1` (`#80`) fails deserialization. |
| `pandas` / `numpy` | `2.2.3` / `1.26.4` | `2.2.3` / `1.26.4` | — | Coupled to `scikit-learn==1.6.1` & Python `3.12` wheels. |

## 3. Backend Development & Security Tooling (`backend/requirements-dev.txt`)

| Package | Baseline (`main`) | Stabilized (`PR #91`) | PR `#83` Status | Compatibility Notes |
| --- | --- | --- | --- | --- |
| `pytest` / `pytest-asyncio` / `pytest-cov` | `9.2.0` / `1.5.0` / `6.1.1` | `9.2.0` / `1.5.0` / `6.1.1` | — | Test runner + >=60% coverage threshold enforcement. |
| `httpx` | `0.28.1` | **`0.29.0`** | — | Starlette `TestClient` / ASGI client; upgraded cleanly via PR `#91`. |
| `mongomock` | `4.3.0` | `4.3.0` | — | Isolated unit/contract test database double. |
| `PyYAML` | — (`6.0.x`) | explicit dep | — | Required for `.github/dependabot.yml` architecture tests. |
| `ruff` | `0.11.6` | **`0.17.6`** | — | Lint check passes cleanly (`All checks passed!`) via PR `#91`. |
| `mypy` | `1.15.0` | `1.15.0` | **PR `#83` (`2.4.1`, 6/6 green)** | Rebase PR `#83` (`@dependabot rebase`) after PR `#91` merges (`requirements-dev.txt` adjacent lines). |
| `bandit` | `1.8.3` | **`1.9.4`** | — | `1.9.4` flagged `B105` on `"***REDACTED***"` literal in `app/core/settings.py`; fixed cleanly in PR `#91` (`_REDACTED_VALUE`). |
| `pip-audit` | `2.9.0` | **`2.10.1`** | — | Outputs duplicate transitive `ecdsa` entry (`3` raw advisories mapping to `PYSEC-2026-4298` & `PYSEC-2026-1325`). |

## 4. Frontend Dependencies (`frontend/package.json`)

| Package | Baseline (`main`) | Stabilized (`PR #92`) | PR `#85` Status | Compatibility Notes |
| --- | --- | --- | --- | --- |
| `react` / `react-dom` / `react-router-dom` | `^19.2.5` / `^7.14.2` | `^19.2.5` / `^7.14.2` | **PR `#85` (`react@^19.3.1`)** | Rebase PR `#85` onto `main` after PR `#92` merges (`package.json` / `package-lock.json` lockfile reconciliation). |
| `lucide-react` | `^1.11.0` | `^1.11.0` | **PR `#85` (`^1.88.0`)** | Included in `frontend-minor-patch` group (`#85`). |
| `eslint` / `@eslint/js` | `^9.39.4` / `^9.39.4` | **`^10.16.0` / `^10.0.1`** | — | Coordinated upgrade in PR `#92` (+ `api.js` `preserve-caught-error` `{ cause: error }`). Supersedes `#86` & `#87`. |
| `@babel/core` | `^7.29.0` | `^7.29.0` | — | **Deferred (`#88`)**: Babel 7 plugins (`eslint-plugin-react-hooks`, `babel-plugin-react-compiler`) require `@babel/*@^7.x`. |
| `vite` / `@vitejs/plugin-react` / `@tailwindcss/vite` | `^8.0.9` / `^6.0.1` / `^4.2.4` | `^8.0.9` / `^6.0.1` / `^4.2.4` | **PR `#85` (`@vitejs/plugin-react@^6.3.1`, `@tailwindcss/vite@^4.3.5`)** | Zero npm advisories across production and development trees (`0` critical/high/moderate/low). |
| `@rolldown/plugin-babel` / `@types/react*` / `eslint-plugin-react-refresh` / `globals` | `^0.2.3` / `^19.2.14` / `^0.5.2` / `^17.5.0` | `^0.2.3` / `^19.2.14` / `^0.5.2` / `^17.5.0` | **PR `#85` (`^0.3.2`, `^19.3.3`, `^0.5.8`, `^17.15.0`)** | Native Windows `@rolldown/binding-win32-x64-msvc` blocked by Windows App Control locally; Linux Docker/CI builds pass cleanly. |

## 5. GitHub Actions Workflows (`.github/workflows/*.yml`)

| Action | Baseline (`main`) | Dependabot PR | Disposition & Remaining Templates |
| --- | --- | --- | --- |
| `actions/setup-python` | `v5` (`a26af69...`) | **PR `#74` (`v7.1.0`, `6d4fd22...`)** | **6/6 green**, conflict-free; `ci.yml`, `security.yml` -> **Merge**. (`release.yml` also stays consistent on manual follow-up). |
| `actions/setup-node` | `v4` (`49933ea...`) | **PR `#75` (`v7.2.0`, `8fccf15...`)** | **6/6 green**, conflict-free; `ci.yml`, `security.yml` -> **Merge**. (`deploy-staging.yml` & `release.yml` still reference v4/v5 outside Dependabot's CI triggers). |
| `actions/checkout` | `v4` (`11d5960...`) | **PR `#76` (`v7.0.1`, `3d3c42e...`)** | **6/6 green**, conflict-free; `ci.yml`, `container.yml`, `security.yml` -> **Merge**. |
| `actions/upload-artifact` | `v4` (`ea165f8...`) | **PR `#78` (`v7.0.2`, `cf430e0...`)** | **6/6 green**, conflict-free; `ci.yml`, `container.yml`, `security.yml` -> **Merge**. |
