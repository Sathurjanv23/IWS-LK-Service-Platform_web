# ADR-005: Explicit Application Dependency Composition

- **Status:** Accepted
- **Context:** Global `MongoClient` and settings objects are initialized at import time across modules.
- **Decision:** Centralize application construction via a `create_app()` factory and explicit FastAPI `Depends()` provider wiring in `app/bootstrap/`, preserving `main:app` for Uvicorn.
- **Alternatives Considered:** Third-party IoC container (rejected: FastAPI `Depends` + explicit factory functions are native, typed, and simpler).
- **Consequences:** Clean dependency overrides in tests, deterministic startup/shutdown lifecycle, no hidden global state.
- **Reversal Conditions:** None anticipated; scales cleanly with FastAPI.
