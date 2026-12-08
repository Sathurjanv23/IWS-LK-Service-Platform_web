# 09 | Microservices migration and deployment plan

**Status:** Provisional blueprint / pending repository verification.

## Principle
Use strangler-style incremental migration, not a big-bang rewrite. Each extraction must demonstrate independent deployability, clear ownership, measurable value and a rollback path. A microservice is not merely a directory or an extra container.
| Stage | Scope and exit gate |
| --- | --- |
| A: Baseline | Record actual architecture, tests, CI, dependencies; reproduce local application |
| B: Modularize | Define contexts, module interfaces, domain tests and ownership; no cross-module shortcuts |
| C: Platform | Container builds, configuration, gateway, private networks, tracing, secrets, staging |
| D: Low-risk extraction | Notifications/background jobs and AI inference where justified; versioned contracts |
| E: Transaction domains | Extract payment only after ledger, reconciliation and idempotency are proven; booking after consistency tests |
| F: Scale | Split other contexts only for load, release cadence, team ownership or fault isolation |
## Event choreography
JobPublished -> matching/notification; WorkerAssigned -> booking confirmation; CompletionSubmitted -> client notification; ClientApprovedCompletion -> eligible settlement request; PaymentSettled -> invoice/analytics. Distinguish completion from approval. Publish after committed state via transactional outbox; consumers deduplicate and tolerate out-of-order delivery. Version event schemas and minimize personal data.
## Cutover procedure
Define ADR and contract; build parity tests; migrate/backfill with reconciliation; shadow safe read traffic if appropriate; route a small cohort via feature flags; observe SLOs and errors; roll back routing if gates fail. Never dual-write financial data without a proven consistency strategy. Preserve old routes until migration clients are verified.
## Deployment and operations
Use development, staging and production isolation, environment-specific credentials, immutable artifacts, migration gates, manual production approval, backup/restore drills, runbooks, on-call ownership and incident severity policy. Kubernetes/Terraform are later options based on real operational need and cost.
