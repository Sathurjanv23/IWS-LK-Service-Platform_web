# IWS.LK DevSecOps Platform Index

This directory documents the CI/CD architecture, automated security gates, testing strategy, dependency governance, release controls, and incident runbooks established in **FEAT-003**.

## Document Map

| Document | Scope & Purpose |
| --- | --- |
| [CI_CD_ARCHITECTURE.md](CI_CD_ARCHITECTURE.md) | Modular GitHub Actions workflows, least-privilege tokens, SHA pinning, and concurrency |
| [SECURITY_GATES.md](SECURITY_GATES.md) | Gitleaks, Bandit SAST, SCA policy, Trivy IaC/image scanning, OWASP ZAP DAST, and SBOMs |
| [DEPENDENCY_POLICY.md](DEPENDENCY_POLICY.md) | PyPI/npm lockfiles, Dependabot multi-ecosystem updates, and ML artifact compatibility |
| [SECURITY_EXCEPTION_REGISTER.md](SECURITY_EXCEPTION_REGISTER.md) | Time-bound `python-jose`/`ecdsa` exceptions and active `SEC-001`/`SEC-005` trackers |
| [TESTING_STRATEGY.md](TESTING_STRATEGY.md) | Pytest, MongoDB isolation, coverage ratchet, Node tests, OpenAPI contracts, and Playwright E2E |
| [ENVIRONMENT_MATRIX.md](ENVIRONMENT_MATRIX.md) | Development, testing, staging, and production boundaries (including `SEC-001` prod block) |
| [RELEASE_POLICY.md](RELEASE_POLICY.md) | Semantic versioning rules, release gates, and immutable bundle checksums |
| [ROLLBACK_RUNBOOK.md](ROLLBACK_RUNBOOK.md) | Verified container digest rollback and post-rollback smoke verification |
| [AUTHZ_OPERATIONS_RUNBOOK.md](AUTHZ_OPERATIONS_RUNBOOK.md) | Authorization backfill, non-destructive seed rollback, step-up MFA, and audit troubleshooting |
| [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) | Security incident triage, secret revocation protocol, and escalation flow |
