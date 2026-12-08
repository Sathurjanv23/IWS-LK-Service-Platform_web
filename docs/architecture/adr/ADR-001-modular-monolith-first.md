# ADR-001: Modular Monolith Before Microservices Extraction

- **Status:** Accepted
- **Context:** IWS.LK currently operates as a single FastAPI + MongoDB + React application with 61 passing tests and an early-stage team.
- **Decision:** Structure the codebase as a modular monolith with strict bounded contexts before extracting microservices.
- **Alternatives Considered:** Immediate microservices split (rejected: high operational overhead, premature network boundaries, no distributed observability or data ownership baseline yet).
- **Consequences:** Single deployable process with fast in-process calls, while enforcing Clean Architecture seams for future strangler-fig extraction.
- **Reversal Conditions:** Independent scaling bottlenecks, conflicting release cadences, or regulatory isolation needs (e.g., payments/AI inference) after FEAT-002+.
