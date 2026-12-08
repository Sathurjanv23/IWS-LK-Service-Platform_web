# ADR-003: MongoDB Preservation During Foundation Phase

- **Status:** Accepted
- **Context:** All 13 existing collections, indexes, and tests use MongoDB + PyMongo.
- **Decision:** Preserve MongoDB and existing collection schemas throughout FEAT-002 while encapsulating access behind repository protocols and centralized lifecycle management.
- **Alternatives Considered:** Immediate PostgreSQL rewrite during FEAT-002 (rejected: breaks existing behavior and exceeds architecture foundation scope).
- **Consequences:** Zero data migration risk in FEAT-002; repository ports make future PostgreSQL adoption for booking/ledger (`FEAT-011`/`FEAT-014`) clean.
- **Reversal Conditions:** Transactional ledger and non-overlapping booking slots in `FEAT-011`/`FEAT-014` will evaluate PostgreSQL via dedicated ADR.
