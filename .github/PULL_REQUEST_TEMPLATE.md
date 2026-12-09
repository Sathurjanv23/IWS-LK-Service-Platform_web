## Summary

Describe what changed and why. Reference any roadmap increment (`FEAT-xxx`) and target dependency PR if stacked.

## Change Classification
- [ ] Bug fix (backward-compatible)
- [ ] Feature / Enterprise architecture increment
- [ ] DevSecOps / CI / Security hardening
- [ ] Documentation only

## Verification & Quality Gates
- [ ] Backend: `ruff`, `mypy`, `bandit`, and `pytest` pass locally (no production DB connections)
- [ ] Frontend: `npm run test:coverage`, `npm run lint` (`0` errors, `0` warnings), and `npm run build` pass
- [ ] API Contracts: OpenAPI baseline compatibility tests pass without unapproved breaking changes
- [ ] E2E / Container checks pass in CI

## Security & Privacy Checklist
- [ ] No hardcoded credentials, API keys, tokens, or real `.env` values added (`Gitleaks` clean)
- [ ] Authorization, ownership, and input validation boundaries remain enforced server-side
- [ ] New dependency advisories checked via `scripts/run-sca-audit.py`
- [ ] Documentation and rollback impact noted if touching deployment, containers, or auth
