# Dependency Direction & Module Boundary Rules

1. **Inward Dependency Direction:**
   - `domain/` MUST NOT import `fastapi`, `starlette`, `pymongo`, `infrastructure/`, `api/`, or `presentation/`.
   - `application/` MUST depend only on `domain/`, `shared/` kernel primitives, and Python standard library / `typing` `Protocol`s — NOT concrete `pymongo` clients or `fastapi.Request`.
   - `infrastructure/` implements `application/`/`domain/` ports using PyMongo, filesystem, or external HTTP adapters.
   - `api/` & `presentation/` depend on `application/` use cases and `bootstrap/` DI providers.
2. **Cross-Module Boundaries:**
   - Modules MUST NOT import private repositories or directly mutate another module's collections (except explicitly documented legacy compatibility shims scheduled for migration).
   - Inter-module coordination uses public module interfaces or domain event contracts.
3. **Shared Kernel Policy:**
   - `app/shared/` contains ONLY generic primitives (IDs, `UtcClock`, `PageRequest`/`PageResult`, `DomainError` base, `CorrelationContext`, `DomainEvent`). No domain-specific business rules belong in `shared/`.
4. **Compatibility & API Policy:**
   - Legacy unversioned routes MUST remain operational until all frontend/client consumers migrate to `/api/v1/...`.
