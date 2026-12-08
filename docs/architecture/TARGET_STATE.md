# Target Architecture State (FEAT-002 Foundation vs. Future)

## FEAT-002 Target (Implemented Incrementally in FEAT-002)
- **Clean-Architecture Modular Monolith:** Separate `core/`, `shared/`, `modules/`, `infrastructure/`, `api/`, `bootstrap/`, and `ml/`.
- **Layering inside Business Modules:** `domain/` (pure entities, value objects, invariants, domain events) -> `application/` (use cases, repository protocols, commands/queries) -> `infrastructure/` (MongoDB repository adapters) -> `presentation/` (FastAPI routers, Pydantic schemas).
- **Composition Root:** FastAPI `create_app()` factory + explicit DI providers (`bootstrap/`), centralized MongoDB lifecycle, global exception mapping, `/api/v1` versioned routers with legacy backward compatibility, structured logging with secret redaction, and Docker Compose local setup.

## Planned Future Targets (Out of Scope for FEAT-002)
- Multi-tenancy (`FEAT-006`), PostgreSQL ACID booking/ledger (`FEAT-011`/`FEAT-014`), Redis/RabbitMQ durable outbox (`FEAT-013`), and strangler-fig microservices extraction (`FEAT-024`).
