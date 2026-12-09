# FEAT-003 Dependency Update & Dependabot Triage Report (`#74–#88`)

**Audit Date:** 2026-12-09  
**Verified `origin/main` SHA:** `f78907805f7f1fee09152b4e89e5a64bbb08cf05`  
**Scope:** All 15 open Dependabot pull requests (`#74–#88`) and 4 corrective stabilization PRs (`#89–#92`)

## 1. Executive Summary
- **Zero emergency security updates in `#74–#88`:** All 15 Dependabot PRs were routine scheduled version bumps (`labels: []`; `npm audit` = **0** vulnerabilities across prod/dev; `pip-audit` shows no new unapproved advisories).
- **Root causes of the 5 failing PRs (`#77, #80, #81, #82, #86`):** All five failures originated from uncoordinated major/minor dependency upgrades or multi-concern grouping—NOT regressions on `main` (whose CI `48292849185`, `48292849344`, `48292849204` passed all 6 jobs cleanly).
- **Resolution executed cleanly without duplicating valid PRs:**
  - `#74, #75, #76, #78, #84` remain valid green PRs and merge **conflict-free** after PRs `#89–#92` + docs.
  - `#83` (`mypy==2.4.1`) and `#85` (`frontend-minor-patch`) remain valid green PRs, requiring only `@dependabot rebase` after `#91`/`#92` merge due to adjacent lines in `requirements-dev.txt` and `package.json`/`package-lock.json`.
  - `#81` was safely split into **PR `#90`** (runtime upgrades) and **PR `#91`** (dev-tooling + `bandit==1.9.4` `B105` fix).
  - `#86` + `#87` were unified cleanly into **PR `#92`** (coordinated ESLint `10.16.0` + `@eslint/js 10.0.1` + `preserve-caught-error` fix).
  - `#77`, `#79`, `#80`, `#82`, `#88` are deferred as incompatible / uncoordinated updates and protected from re-generation by **PR `#89`** (`.github/dependabot.yml` hardening).

## 2. Per-PR Forensic Triage Matrix (`#74–#88`)

| PR # | Package / Scope | Version Change | Direct / Transitive | Update Type | Security Advisory | CI Result | Exact Root Cause / Conflict Note | Final Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **#74** | `actions/setup-python` (CI) | `5.6.0 -> 7.1.0` | CI action (direct SHA) | Major (Node 24 runner) | None | **6/6 PASS** | Verified 40-char commit SHA (`6d4fd22...`); moves off deprecated Node 20 Actions runtime. Merge-tree clean after `#92`. | **MERGE** (clean) |
| **#75** | `actions/setup-node` (CI) | `4.4.0 -> 7.2.0` | CI action (direct SHA) | Major (Node 24 runner) | None | **6/6 PASS** | Verified 40-char commit SHA (`8fccf15...`); clean workflow CI update. Merge-tree clean after `#92`. | **MERGE** (clean) |
| **#76** | `actions/checkout` (CI) | `4.4.0 -> 7.0.1` | CI action (direct SHA) | Major (Node 24 runner) | None | **6/6 PASS** | Verified 40-char commit SHA (`3d3c42e...`); clean across `ci.yml`, `container.yml`, `security.yml`. Merge-tree clean after `#92`. | **MERGE** (clean) |
| **#77** | `python` Docker base (`/backend`) | `3.12-slim -> 3.13-slim` | Container base (direct) | Minor (`3.12 -> 3.13`) | None | **FAIL** (`Container Build`) | `numpy==1.26.4` has no `cp313` wheels -> sdist build failed (`Unknown compiler(s): cc/gcc`); drifts `.python-version` `3.12` & CI `"3.12"`. Protected by `#89`. | **DEFERRED / CLOSE** |
| **#78** | `actions/upload-artifact` (CI) | `4.6.2 -> 7.0.2` | CI action (direct SHA) | Major (Node 24 runner) | None | **6/6 PASS** | Verified 40-char commit SHA (`cf430e0...`); artifact upload/download verified on PR `#78`. Merge-tree clean after `#92`. | **MERGE** (clean) |
| **#79** | `node` Docker base (`/frontend`) | `20-alpine -> 26-alpine` | Container builder (direct) | Major (`20 -> 26`) | None | **6/6 PASS** | Causes toolchain drift vs `.nvmrc` `20` & `ci.yml`/`security.yml` `node-version: 20`; builder image discarded before `nginx-unprivileged` anyway. Protected by `#89`. | **DEFERRED / CLOSE** |
| **#80** | `scikit-learn` (`ml-stack` runtime) | `1.6.1 -> 1.9.1` | Direct runtime | Minor (`1.6 -> 1.9`) | None | **FAIL** (`Backend CI`) | `test_ml_artifacts_exist_and_load_deterministically` failed (`assert None is not None`) after `InconsistentVersionWarning` unpickling `1.6.1` `.joblib` models. Protected by `#89`. | **INCOMPATIBLE / CLOSE** |
| **#81** | `backend-runtime` group (9 pkgs) | Mixed runtime + dev | Direct runtime + dev | Minor / Patch | None | **FAIL** (`Backend CI`) | Mixed 5 runtime + 4 dev pkgs; `bandit==1.9.4` flagged `B105` on `"***REDACTED***"` in `settings.py:195`. Safely replaced by **PR `#90`** & **PR `#91`**. | **SUPERSEDED BY #90 & #91 — CLOSE** |
| **#82** | `bcrypt` (Auth runtime) | `4.0.1 -> 5.1.0` | Direct runtime | Major (`4.x -> 5.x`) | Linked to `SEC-005` design | **FAIL** (`Backend CI`) | 10 auth/profile failures + coverage `57% < 60%`; `passlib==1.7.4` raises `AttributeError: __about__` & `ValueError` (>72 bytes). Deferred to `FEAT-004` (`#89` ignores major). | **INCOMPATIBLE (`FEAT-004`) / CLOSE** |
| **#83** | `mypy` (Backend dev) | `1.15.0 -> 2.4.1` | Direct dev | Major (`1.x -> 2.x`) | None | **6/6 PASS** | Clean typing bump; adjacent to `ruff`/`bandit`/`pip-audit` modified in PR `#91` (`requirements-dev.txt`), so rebase cleanly after `#91` merges. | **REBASE (`@dependabot rebase`) AFTER #91, THEN MERGE** |
| **#84** | `pillow` (Backend runtime floor) | `>=10.0.0 -> >=13.0.0` | Direct runtime | Major constraint floor | None | **6/6 PASS** | Matches already-installed `pillow==13.0.0` runtime cleanly; merge-tree clean onto `#90`–`#92`. | **MERGE** (clean) |
| **#85** | `frontend-minor-patch` (11 updates) | React `19.3.1`, Lucide `1.88.0`, Vite plugins, Tailwind `4.3.5`, etc. | Direct + lockfile prod/dev | Minor / Patch | None | **6/6 PASS** | Valid non-ESLint updates; conflicts in `package.json`/`package-lock.json` with PR `#92` ESLint 10 lines -> rebase after `#92` merges. | **REBASE (`@dependabot rebase`) AFTER #92, THEN MERGE** |
| **#86** | `@eslint/js` (Frontend dev) | `^9.39.4 -> ^10.0.1` | Direct dev | Major (`9 -> 10`) | None | **FAIL** (`Frontend CI`, `E2E`, `Container`) | Uncoordinated split from `#87`; `npm ci` `ERESOLVE` peer conflict (`@eslint/js@10.0.1` requires `eslint@^10.0.0`). Unified into **PR `#92`**. | **SUPERSEDED BY #92 — CLOSE** |
| **#87** | `eslint` (Frontend dev) | `^9.39.4 -> ^10.16.0` | Direct dev | Major (`9 -> 10`) | None | **6/6 PASS** (uncoordinated) | Passed only while leaving `@eslint/js` stale at `9.39.4`; superseded by coordinated ESLint 10 migration in **PR `#92`** (which also fixes `preserve-caught-error`). | **SUPERSEDED BY #92 — CLOSE** |
| **#88** | `@babel/core` (Frontend dev) | `^7.29.17 -> ^8.1.5` | Direct dev | Major (`7 -> 8`) | None | **6/6 PASS** (bloated tree) | `eslint-plugin-react-hooks@7.1.1` & `babel-plugin-react-compiler@1.0.0` still depend on `@babel/*@^7.x`, forcing duplicate Babel 7 & 8 trees. Protected by `#89`. | **DEFERRED / CLOSE** |
