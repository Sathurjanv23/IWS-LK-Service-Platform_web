# FEAT-002 Master Plan — Enterprise Architecture Foundation

**Starting `origin/main` SHA:** `3860d02dbd20896fd513ab79e8eff2e8369b3edc`  
**Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`

## Objective
Transform the existing verified FastAPI + MongoDB + React modular monolith into a Clean-Architecture, domain-oriented modular monolith with explicit bounded contexts, validated configuration, centralized database lifecycle, repository/service abstractions, composition root DI, standardized exceptions, `/api/v1` versioning with backward compatibility, structured logging, in-process domain events, consistency controls, health/readiness probes, frontend feature modularization, Docker infrastructure, architecture regression enforcement, and a future microservices blueprint — while preserving 100% of existing working functionality and tests.

## Execution Increments (001–021)
| Inc | Branch | Base | Scope |
| --- | --- | --- | --- |
| 001 | `feat/002-01-baseline-preflight` | `main` | Repository/CI preflight, `SEC-006` prod dependency remediation (`axios`/`firebase` removal + `react-router-dom` update), baseline docs |
| 002 | `feat/002-02-architecture-governance` | `01` | Architecture rules & 7 ADRs in `docs/architecture/` |
| 003 | `feat/002-03-backend-structure` | `02` | Enterprise `backend/app/` package layout (`core`, `shared`, `modules`, `infrastructure`, `api`, `bootstrap`) with compatibility shims |
| 004 | `feat/002-04-domain-boundaries` | `03` | Bounded contexts, shared kernel primitives, entities/VOs, context map, unit tests |
| 005 | `feat/002-05-configuration-management` | `04` | Environment-aware validated settings (`dev`/`test`/`staging`/`prod`), fail-fast prod rules, secret redaction |
| 006 | `feat/002-06-database-infrastructure` | `05` | Centralized MongoDB client lifecycle, pooling, timeouts, index registry, non-blocking access |
| 007 | `feat/002-07-repository-abstractions` | `06` | Typed Repository protocols & MongoDB adapters (`users`, `workers`, `tasks`, `applications`, `reviews`) |
| 008 | `feat/002-08-application-services` | `07` | Application use-case services for profile, task creation/listing, applications, lifecycle transitions |
| 009 | `feat/002-09-dependency-injection` | `08` | Central FastAPI composition root & `create_app()` factory preserving `main:app` |
| 010 | `feat/002-10-exception-handling` | `09` | Domain/application exception hierarchy & RFC-9457 problem-details mapping |
| 011 | `feat/002-11-api-standards` | `10` | Typed Pydantic contracts, pagination bounds, safe serialization (no secret/hash leaks) |
| 012 | `feat/002-12-api-versioning` | `11` | `/api/v1/...` versioned routers sharing services with legacy routes + compatibility tests |
| 013 | `feat/002-13-structured-logging` | `12` | Correlation ID middleware, JSON/structured logs, automatic secret/token/OTP redaction |
| 014 | `feat/002-14-domain-events` | `13` | Versioned domain event envelope & in-process dispatcher (non-durable documented explicitly) |
| 015 | `feat/002-15-consistency-foundation` | `14` | Atomic conditional state transitions, unique guards, idempotency contract & future outbox spec |
| 016 | `feat/002-16-health-readiness` | `15` | `/health/live`, `/health/ready`, `/health/startup` + bounded DB checks preserving `/health` |
| 017 | `feat/002-17-frontend-architecture` | `16` | Feature-oriented frontend structure (`app/`, `config/`, `features/`, `i18n/`, `services/`) preserving UI & EN/TA/SI |
| 018 | `feat/002-18-container-foundation` | `17` | Backend/Frontend Dockerfiles, `.dockerignore`, `docker-compose.yml`, container health checks |
| 019 | `feat/002-19-architecture-enforcement` | `18` | AST-based dependency-direction & cycle tests integrated into CI |
| 020 | `feat/002-20-microservices-blueprint` | `19` | Complete microservices extraction blueprint & updated enterprise architecture docs |
| 021 | `feat/002-21-final-verification` | `20` | Full cumulative verification, closure reports, and integration PR to `main` |
