# Persistence Consistency, Concurrency, and Future Outbox Strategy

## Current Verified Protections (FEAT-002)
1. **Unique Indexes:** `users(email)`, `applications(task_id, worker_id)`, `reviews(task_id, reviewer_id)`, `invoices(invoice_number)`, `files(file_id)`, `idempotency_keys(scope, key)`.
2. **Atomic Conditional Transitions:** `MongoTaskRepository.conditional_status_update()` performs single-document atomic `find_one_and_update` matching `{"_id": oid, "status": expected_status}` and incrementing `version`, preventing double worker assignment races.
3. **Optimistic Concurrency & Idempotency:** `atomic_versioned_update()` and `MongoIdempotencyStore` (`execute_idempotent()`) guard against concurrent overwrites and duplicate mutations.

## MongoDB Transaction Limitation & Safe Index Migration Procedure
- Standalone MongoDB instances (including default single-node Docker dev containers) do **not** support multi-document ACID transactions (`ClientSession.with_transaction` requires a Replica Set). Do NOT assume multi-document ACID guarantees on standalone MongoDB; PostgreSQL or replica-set verification is required for `FEAT-011` (Booking) and `FEAT-014` (Payments).
- **Safe Unique Index Rollout:** Before adding any new unique index on production data, run a read-only aggregation audit for duplicates, resolve or quarantine conflicting records with owner sign-off, and never auto-delete production rows.

## Future Distributed Patterns (FEAT-013 / FEAT-014)
- **Transactional Outbox & Inbox:** Write domain events inside the same ACID transaction as business state; a relay worker publishes to RabbitMQ/Kafka with exponential-backoff retries and Dead-Letter Queues (DLQ); consumers deduplicate via `inbox(event_id)` unique keys.
- **Sagas:** Orchestrate multi-service workflows (e.g., booking -> escrow hold -> settlement) with explicit compensating actions.
