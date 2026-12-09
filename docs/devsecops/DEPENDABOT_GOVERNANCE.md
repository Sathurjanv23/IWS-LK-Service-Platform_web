# Dependabot Governance & Automated Dependency Policy

**Effective Baseline:** Hardened in PR `#89` (`fix/003-30-dependabot-governance`)  
**Configuration File:** `.github/dependabot.yml`  
**Validation Tests:** `backend/tests/architecture/test_dependabot_config.py`, `backend/tests/architecture/test_runtime_consistency.py`  
**Security Exception Gate:** `scripts/run-sca-audit.py` + `docs/devsecops/security-exceptions.json`

## 1. Why Dependabot Governance Was Hardened
Prior to stabilization, Dependabot (`PRs #74–#88`) generated 15 simultaneous routine version-update pull requests, five of which immediately broke GitHub Actions checks:
- **Bundled runtime + tooling group (`#81`):** Mixed runtime packages (`uvicorn`, `passlib`, `pydantic`, `email-validator`, `slowapi`) with SAST/lint/test dev tools (`ruff`, `bandit`, `pip-audit`, `httpx`), blocking runtime security/patch updates behind a `bandit==1.9.4` B105 rule change.
- **Unprotected `scikit-learn` minor bump (`#80`):** Only ignored major versions (`version-update:semver-major`), allowing `scikit-learn 1.6.1 -> 1.9.1`, which broke deterministic deserialization of the five `1.6.1` `.joblib` artifacts in `tests/test_ml_smoke.py`.
- **Uncoordinated ESLint split (`#86` & `#87`):** Updated `@eslint/js@^10.0.1` separately from `eslint@^10.16.0`, failing `npm ci` with `ERESOLVE` peer-dependency conflicts.
- **Runtime drift PRs (`#77`, `#79`) & incompatible auth/transpiler majors (`#82`, `#88`):** Proposed `python:3.13-slim`, `node:26-alpine`, `bcrypt 5.1.0`, and `@babel/core 8.1.5` independently of pinned CI toolchains, `numpy==1.26.4` Python 3.12 wheels, and `passlib==1.7.4` constraints.

## 2. Enforced `.github/dependabot.yml` Architecture

| Ecosystem / Directory | Schedule | PR Limit | Grouping Strategy | Compatibility Restrictions (`update-types`) |
| --- | --- | --- | --- | --- |
| `pip` (`/backend`) | `weekly` (Monday 06:00 UTC) | `5` | 1) `ml-stack` (`scikit-learn`, `numpy`, `scipy`, `pandas`, `joblib` — `patch` only)<br>2) `backend-runtime` (`fastapi`, `starlette`, `pydantic*`, `uvicorn*`, `pymongo`, `slowapi`, `passlib`, `email-validator`, `python-multipart`, `python-dotenv`, `requests`, `pillow` — `minor`/`patch`)<br>3) `backend-dev-tooling` (`pytest*`, `httpx`, `ruff`, `mypy`, `bandit`, `pip-audit`, `mongomock`, `pyyaml` — `minor`/`patch`) | Ignore `version-update:semver-major` & `version-update:semver-minor` on `scikit-learn`, `numpy`, `scipy`, `pandas`, `joblib`; ignore `version-update:semver-major` on `bcrypt` (assigned to `FEAT-004` / `SEC-005`). Security updates remain **enabled**. |
| `npm` (`/frontend`) | `weekly` (Monday 06:00 UTC) | `5` | 1) `eslint-stack` (`eslint`, `@eslint/js`, `eslint-plugin-*`, `globals` — `minor`/`patch`)<br>2) `frontend-minor-patch` (`minor`/`patch`, excluding `eslint-stack`) | Ignore `version-update:semver-major` on `@babel/core` & `@babel/*` while `eslint-plugin-react-hooks`/`babel-plugin-react-compiler` remain on Babel 7 peers. Non-overlapping `exclude-patterns` enforced by architecture tests. |
| `npm` (`/e2e`) | `weekly` (Monday 06:00 UTC) | `3` | `playwright-minor-patch` (`@playwright/test` — `minor`/`patch`) | Isolated Playwright workspace; prevents uncoordinated browser/CI mismatches. |
| `github-actions` (`/`) | `weekly` (Monday 06:00 UTC) | `4` | `actions-minor-patch` (`actions/*`, `github/*`, `gitleaks/*`, `aquasecurity/*`, `anchore/*` — `minor`/`patch`) | Allows controlled SHA-pinned workflow updates without drowning CI queues. |
| `docker` (`/backend`) | `weekly` (Monday 06:00 UTC) | `1` | Unbundled base image checks | Ignore `version-update:semver-major` & `version-update:semver-minor` on `python` so base image stays aligned with `.python-version` (`3.12`) & CI workflows until coordinated runtime migration. |
| `docker` (`/frontend`) | `weekly` (Monday 06:00 UTC) | `1` | Unbundled base image checks | Ignore `version-update:semver-major` & `version-update:semver-minor` on `node` (builder stage) + `nginxinc/nginx-unprivileged` so Docker stays aligned with `.nvmrc` (`20`) & CI workflows. |

## 3. Security Update Preservation & Escalation Policy
1. **No blind security suppression:** All ignore rules strictly target `version-update:semver-major` (and `semver-minor` where API/ABI/wheel boundaries are pinned to `3.12`/`20`/`1.6.1`). GitHub Dependabot **security-update** alerts and PRs are NEVER ignored.
2. **Architectural Enforcement in CI:** `backend/tests/architecture/test_dependabot_config.py` parses `.github/dependabot.yml` directly on every PR to assert group separation, non-overlapping exclusions, PR limits, and `ml-stack` / `bcrypt` / `babel` protections. `test_runtime_consistency.py` asserts parity between `.python-version`, `.nvmrc`, `backend/Dockerfile`, `frontend/Dockerfile`, `.github/workflows/ci.yml`, `.github/workflows/security.yml`, and `.github/workflows/release.yml`.
3. **Coordinated Major Migration Protocol:** Whenever a security advisory requires upgrading a restricted dependency (`python`, `node`, `scikit-learn`, `bcrypt`, `python-jose`), engineers execute a coordinated multi-file branch updating code, tests, `.python-version`/`.nvmrc`, Dockerfiles, workflows, or retrained `.joblib` artifacts together under full CI verification rather than merging isolated Dependabot bumps.
