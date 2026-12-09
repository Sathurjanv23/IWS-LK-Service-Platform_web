# Contributing to IWS.LK

Thank you for contributing to the IWS.LK Service Platform. Follow this guide to keep code quality, security gates, and stacked pull requests reproducible.

## Development Setup

See [docs/DEVELOPMENT_SETUP.md](docs/DEVELOPMENT_SETUP.md) for OS-specific scripts:
- Windows: `./scripts/dev-setup.ps1` and `./scripts/run-tests.ps1`
- Linux / macOS: `./scripts/dev-setup.sh` and `./scripts/run-tests.sh`

## Stacked Pull Request Workflow

1. Branch each focused change from the verified preceding branch (or `main` for standalone work).
2. Keep one cohesive logical concern per commit and PR.
3. Run all relevant checks before pushing:
   - Backend: `python -m ruff check ...`, `python -m mypy`, `python -m bandit -c pyproject.toml -r app main.py`, `python -m pytest -p no:cacheprovider --cov=app`
   - Frontend: `npm run test:coverage`, `npm run lint` (`--max-warnings 0`), `npm run build`
   - Secret & SCA Gates: `python scripts/run-secret-scan.py --self-test` and `python scripts/run-sca-audit.py`
4. Verify all required GitHub Actions jobs pass on the pushed SHA before requesting review.
5. Never bypass branch protections, skip failing tests, disable lint rules globally, or expose credentials.

## Recommended Branch Protection Settings (`main`)

Because repository-level rulesets require owner/admin privileges to enable in GitHub Settings:
- Require pull request before merging (`>= 1` approval from `CODEOWNERS`)
- Dismiss stale pull request approvals on new commits
- Require status checks to pass before merging: `Backend CI (FastAPI & Pytest)`, `Frontend CI (React, Vite & Lint)`, `E2E Browser Tests (Playwright)`, `Secret Scanning Gate`, `SCA Dependency Security Gate`, `Container Build & Runtime Gate`
- Require conversation resolution before merging and restrict force pushes / branch deletion.
