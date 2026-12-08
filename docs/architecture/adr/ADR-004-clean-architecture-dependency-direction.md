# ADR-004: Clean Architecture Dependency Direction

- **Status:** Accepted
- **Context:** Route handlers currently mix HTTP parsing, business rules, and direct PyMongo calls.
- **Decision:** Enforce inward dependency direction (`presentation` -> `application` -> `domain`; `infrastructure` implements `application`/`domain` ports) verified by automated AST tests.
- **Alternatives Considered:** Unenforced conventions (rejected: architectural drift recurs without CI checks).
- **Consequences:** Domain and use-case tests run fast in memory without FastAPI or MongoDB; legacy routes migrate incrementally with explicit exception tracking.
- **Reversal Conditions:** Narrow, time-bounded documented exceptions for unmigrated legacy route modules.
