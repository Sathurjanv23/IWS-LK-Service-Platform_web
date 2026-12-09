# 08 | Enterprise architecture and product design

**Status:** FEAT-002 Enterprise Modular Monolith Implemented (Verified).

## 1. Current Implemented Architecture (Post-FEAT-002)
```mermaid
flowchart TB
    SPA["React 19 + Vite 8 SPA\n(config/env.js, services/httpClient.js, features/)"] -->|"REST JSON + X-Correlation-ID + Bearer JWT"| MW["API Middleware\n(CorrelationMiddleware + RFC-9457 Exceptions + CORS)"]
    MW --> V1["/api/v1/* Versioned Routers\n+ Legacy Compatibility Routes"]
    V1 --> DI["Composition Root\n(app/bootstrap/providers.py & create_app)"]
    DI --> APP["Application Services\n(IdentityProfileService, TaskApplicationService)"]
    APP --> DOM["Pure Domain & Shared Kernel\n(domain.py, shared/*, DomainEvent)"]
    DI --> REPO["MongoDB Adapters & Consistency\n(Mongo*Repository, IdempotencyStore, CAS)"]
    REPO --> MDB[("MongoDB\n14 collections")]
    V1 --> ML["Confined ML Engine\n(5 .joblib models)"]
    V1 --> FS["Authenticated Storage\n(/uploads/profile-photos & /uploads/private)"]
```

## 2. Explicit Separation of Architecture Stages
1. **Existing Modular Monolith (Pre-FEAT-002):** Legacy route handlers (`app/routes/*.py`) directly using `app.database` globals. Preserved for 100% backward compatibility.
2. **FEAT-002 Deliverables (Implemented Now):** `core/settings.py`, `shared/` kernel, `modules/*/domain.py` + `application.py` + `repositories.py`, `infrastructure/database/` lifecycle + Mongo adapters + idempotency/CAS, `infrastructure/observability/` logging + `/health/live|ready|startup|diagnostics`, `infrastructure/messaging/` in-memory events, `bootstrap/` composition root, `api/v1/`, RFC-9457 exception handlers, frontend `httpClient.js` + `AsyncState.jsx`, Docker Compose, and AST architecture enforcement tests.
3. **FEAT-003 DevSecOps Platform (Implemented Now):** Modular CI/CD/Security/Container/Staging/Release workflows in `.github/workflows/`, Gitleaks `v8.24.2`, Bandit SAST, Ruff/Mypy/ESLint `--max-warnings 0`, `pip-audit`/`npm audit` SCA policy gate, `60%` coverage ratchet (`61.14%` measured), `189`-endpoint OpenAPI contract guard, Playwright Chromium E2E, Trivy `v0.77.0` IaC & container scanning, CycloneDX/SPDX SBOMs, OWASP ZAP DAST, Dependabot, `CODEOWNERS`, and operational runbooks under `docs/devsecops/`.
4. **Planned Future Enterprise & Microservices Stages (`FEAT-004`–`FEAT-025`):** MFA/refresh rotation (`FEAT-004`), multi-tenancy (`FEAT-006`), PostgreSQL booking/ledger (`FEAT-011`/`014`), RabbitMQ transactional outbox (`FEAT-013`), and strangler-fig service extraction (`FEAT-024`).
