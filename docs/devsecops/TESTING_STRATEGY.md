# Enterprise Testing Strategy

## Test Pyramid

| Category | Location / Runner | Database / Isolation Strategy | Purpose |
| --- | --- | --- | --- |
| Unit Tests | `backend/tests/unit/`, `frontend/tests/*.test.mjs` | Zero network or external DB (`TestClient` mocks / Node `test` runner) | Domain logic, config validation, HTTP error normalization, EN/TA/SI translations |
| Integration Tests | `backend/tests/integration/` | `mongomock` + CI `mongo:7` service (`test_iws_db`), bounded `3000ms` timeouts | Repository queries, database lifecycle, idempotency, health/smoke verification |
| API Contract Tests | `backend/tests/contract/` | `FastAPI` OpenAPI schema snapshot (`docs/devsecops/openapi-contract.json`) | Guards 189 legacy & `/api/v1` endpoints, safe DTO field exclusion, status codes |
| Architecture & Governance | `backend/tests/architecture/` | Static AST + YAML + Dockerfile verification | Layer boundaries, non-root containers, SHA pinning, workflow controls, Dependabot |
| Security Regression | `backend/tests/security/` | Isolated fixtures + synthetic scanner checks | RBAC, JWT, file access controls, log redaction, SCA/Gitleaks/ZAP policies |
| Browser E2E | `e2e/tests/*.spec.mjs` | Playwright Chromium against Vite `preview` + live FastAPI `/health` | Auth redirects, EN/TA/SI switcher, mocked login, role route boundaries |

## Coverage Policy
- Backend pytest enforces `--cov=app` with an evidence-based ratchet (`fail_under = 60` in `backend/pyproject.toml`, measured above `61%` on baseline) rather than unverified arbitrary thresholds.
- Frontend uses Node built-in coverage (`npm run test:coverage`) covering HTTP client error handling and trilingual dictionaries cleanly without introducing extra third-party test packages.
