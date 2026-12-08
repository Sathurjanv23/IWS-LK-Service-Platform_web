# 08 | Enterprise architecture and product design

**Status:** Provisional blueprint / pending repository verification.

## Target design
Start with a modular monolith and extract independently justified services. Maintain existing React/FastAPI/MongoDB components if the repository confirms them; adopt TypeScript, SQLAlchemy/Alembic, PostgreSQL, Redis and RabbitMQ only when requirements and ADRs justify them. Keycloak or managed OIDC is an option, not a mandatory rewrite.
## Logical architecture
Clients (web, admin, mobile) > CDN/WAF/TLS > API gateway/BFF > private services > service-owned data. Cross-cutting: identity, service authentication, audit, secrets, observability and deployment controls. Synchronous REST for queries/commands; durable events for asynchronous workflows.
| Bounded context | Responsibility |
| --- | --- |
| Identity / Organization | Accounts, sessions, memberships, roles, tenancy |
| Worker / Marketplace | Profiles, skills, catalog, search, discovery |
| Job / Booking | Applications, quotations, contracts, scheduling, lifecycle |
| Payment | Authorization, ledger, settlement, refunds, reconciliation |
| Communication / Notification | Messaging, email/SMS/push, delivery preferences |
| Trust / File | Verification, disputes, evidence, secure uploads |
| AI / Analytics | Ranking, inference, reporting, aggregated events |
## Implementation standards
Clean Architecture: domain entities/value objects/events; application use cases and ports; infrastructure repositories, messaging and adapters; presentation routes and validation. Enforce dependency direction toward domain. Shared packages contain versioned contracts, not shared business entities or cross-service data access. Use outbox/inbox, idempotency, retries with jitter, dead-letter queues, correlation IDs, circuit breakers and sagas only for genuine distributed workflows.
## Platform and nonfunctional targets
Docker Compose local; CI/CD with GitHub Actions; OpenTelemetry, Prometheus/Grafana and structured logs; infrastructure as code; staging before production. Set measurable SLOs after load baseline, accessibility WCAG 2.2 AA target, localization and secure-by-default settings. Initial candidate targets: 99.9% monthly availability and p95 API latency under 500 ms for ordinary reads, subject to load profile and budget. No Kubernetes requirement until operational need.
