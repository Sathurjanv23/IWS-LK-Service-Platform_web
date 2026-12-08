# 04 | Database architecture and data ownership

**Status:** Provisional blueprint / pending repository verification.

## Design decision (proposed)
Preserve the existing database until its schema, indexes and access paths are verified. Prefer PostgreSQL for transactional booking, organization and finance domains; retain MongoDB for flexible profiles and communication if justified. Avoid introducing a second database until a documented consistency or query requirement warrants it.
| Domain | Proposed storage / invariants |
| --- | --- |
| Identity and organization | PostgreSQL; unique normalized identity; scoped memberships; last-owner protection |
| Jobs and bookings | PostgreSQL; state version; atomic slot reservation; non-overlapping active bookings |
| Payment and billing | PostgreSQL; decimal/minor-unit money, currency, append-only journal, unique provider event |
| Worker and service catalog | MongoDB or PostgreSQL; skill/category indexes; approved profile visibility |
| Chat and notifications | MongoDB or PostgreSQL; conversation membership; message deduplication |
| Cache and coordination | Redis; bounded TTL, quotas, cache invalidation; never sole financial source of truth |
| Evidence and attachments | Private S3-compatible storage; metadata, checksum, scan state, retention |
## Data modeling rules
Every tenant-owned record includes tenant scope; uniqueness and foreign keys include scope where appropriate. Shared marketplace records require explicit public visibility rules. Use stable IDs, UTC timestamps, optimistic concurrency, versioned schemas and documented retention/deletion. Each service owns its logical data and credentials; other services use APIs/events, not cross-service database writes.
## Migration and recovery
- Inventory existing collections/tables, indexes, schema validation and representative anonymized data. Define source-to-target mapping and data quality checks.
- Use expand/contract migrations, backfill with checkpointing, reconciliation and reversible cutover; no destructive migration without explicit approval and tested backup.
- Test duplicate bookings, concurrent acceptance, financial balance, tenant isolation, restore and migration rollback. Record RPO/RTO targets and actual drill results.
## Deliverable evidence
Produce actual ERD, collection/index inventory, data dictionary, ownership map, migration ADR and backup runbook after source inspection.
