# ADR-002: Domain-Oriented Module Boundaries

- **Status:** Accepted
- **Context:** Existing routes, schemas, and helpers are organized by technical layer (`routes/`, `schemas/`, `services/`), coupling domains tightly.
- **Decision:** Organize business capabilities into bounded modules (`identity`, `workers`, `marketplace`, `jobs`, `notifications`, `trust`, `administration`) plus `ml/`.
- **Alternatives Considered:** Keeping flat `routes/` layout (rejected: poor domain ownership and hard-to-prevent cross-collection coupling).
- **Consequences:** Clear ownership per domain; cross-module access goes through public interfaces or events.
- **Reversal Conditions:** Module boundaries may split or merge if domain invariants evolve during FEAT-006–FEAT-015.
