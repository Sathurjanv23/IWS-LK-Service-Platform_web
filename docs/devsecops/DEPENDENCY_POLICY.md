# Dependency Management & Supply Chain Policy

## Runtime vs Development Separation
- **Backend Runtime:** `backend/requirements.txt` (used by `backend/Dockerfile` production image builds and runtime smoke checks).
- **Backend Tooling/Test:** `backend/requirements-dev.txt` (extends `-r requirements.txt` with `pytest`, `pytest-cov`, `ruff`, `mypy`, `bandit`, `pip-audit`, `mongomock`, `PyYAML`).
- **Frontend & E2E:** `frontend/package-lock.json` (`0` npm advisories across production and development scopes) and isolated `e2e/package-lock.json` (`0` npm advisories).

## Automated Update Governance (Dependabot)
Configured in `.github/dependabot.yml` across five ecosystems:
1. PyPI (`/backend`) with grouped ML dependencies and semver-major ignores on `scikit-learn` and `numpy` to prevent silent `.joblib` deserialization incompatibilities.
2. npm (`/frontend`) grouped minor/patch updates.
3. npm (`/e2e`) Playwright test updates.
4. GitHub Actions (`/`) for pinned workflow actions.
5. Docker (`/backend`, `/frontend`) base image updates.

## Exception Handling
Every accepted dependency risk requires an entry in `docs/devsecops/security-exceptions.json` and `SECURITY_EXCEPTION_REGISTER.md` with compensating controls, owner approval, target remediation feature, and expiry date.
