# ADR-016: Future PostgreSQL Extraction Criteria for Multi-Tenant Services

- **Status:** Proposed (`FEAT-006`, Seed `103`)
- **Context:** Per `ADR-003` and `MICROSERVICES_MIGRATION_PLAN.md`, IWS.LK remains a Clean Architecture FastAPI modular monolith backed by MongoDB during foundation features. Future high-integrity transactional modules (billing ledgers, invoicing, multi-row financial escrow, or dedicated organization/identity services) may benefit from PostgreSQL relational ACID guarantees.
- **Decision:** Keep all domain logic, application services, and repository protocols (`backend/app/modules/organizations/repositories.py`) strictly independent of `pymongo`/`bson` (`test_architecture_rules.py`) and trigger PostgreSQL migration evaluation **only** when one or more concrete thresholds are met:
  1. **Transactional ACID Boundary:** Multi-entity financial debit/credit ledger posting or seat-quota billing webhooks (`FEAT-014`+) requiring multi-table serializable transactions without dual-write fragility.
  2. **Scale & Relational Join Density:** Active multi-tenant membership + entitlement + invoice rows exceeding `500,000` records where cross-entity reporting joins outgrow MongoDB aggregation pipelines.
  3. **Compliance / Tenant Residency Isolation:** Enterprise contracts requiring row-level security (`RLS`) policies or per-tenant logical schemas at the database engine layer.
- **Migration Mechanism:** Implement a parallel `PostgresOrganizationRepository` / `PostgresMembershipRepository` behind existing repository `Protocol` abstractions with dual-read/parity verification before cutting over traffic, never modifying domain entity contracts.
- **Consequences:** No premature PostgreSQL infrastructure overhead during `FEAT-006`, while clean architectural boundaries preserve low-cost storage replacement later.
