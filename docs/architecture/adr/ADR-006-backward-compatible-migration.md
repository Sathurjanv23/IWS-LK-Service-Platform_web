# ADR-006: Incremental Backward-Compatible Migration

- **Status:** Accepted
- **Context:** The React SPA and 61 backend tests depend on current unversioned endpoints (`/auth/*`, `/tasks/*`, `/worker/*`, `/user/*`, etc.).
- **Decision:** Introduce `/api/v1/...` versioned endpoints backed by shared application services while retaining all legacy endpoints and compatibility shims.
- **Alternatives Considered:** Flag-day route replacement to `/api/v1` (rejected: breaks existing frontend and regression tests).
- **Consequences:** Zero downtime migration; both legacy and `/api/v1` contracts behave equivalently.
- **Reversal Conditions:** Legacy endpoints may be deprecated only after all clients migrate and deprecation notices are published.
