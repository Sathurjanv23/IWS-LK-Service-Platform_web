# Developer Setup Guide

## Supported Tooling Versions
- **Python:** `3.12` (`.python-version`)
- **Node.js / npm:** `20+` (`.nvmrc`; validated locally on `v24.18.0` / `npm 11.16.0`)
- **MongoDB:** `7` (local daemon or Docker Compose)
- **Docker:** `29+` / Compose `v5+`

## Quick Start
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/dev-setup.ps1`
- **Linux/macOS:** `bash scripts/dev-setup.sh`

## Reproducible Dependency Split
- `backend/requirements.txt`: Production runtime packages only (used by `backend/Dockerfile`).
- `backend/requirements-dev.txt`: Extends `requirements.txt` with test, coverage, lint, typing, and security tooling (`pytest`, `pytest-cov`, `mongomock`, `ruff`, `mypy`, `bandit`, `pip-audit`).

## Running All Checks
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/run-tests.ps1`
- **Linux/macOS:** `bash scripts/run-tests.sh`

## Test Isolation Strategy (Unit vs Integration)
- **Unit/Contract/Security/Arch (no live MongoDB needed):**
  `python -m pytest tests/unit tests/contract tests/security tests/architecture tests/test_admin_auth.py tests/test_auth_flow.py tests/test_ml_smoke.py tests/test_file_access_security.py tests/test_api_security_baseline.py -p no:cacheprovider`
- **Full Suite (requires disposable MongoDB `test_iws_db` or CI `mongo:7` container):**
  `python -m pytest -p no:cacheprovider -v` (configured via `backend/pyproject.toml` and `backend/tests/conftest.py`).
