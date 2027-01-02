# ADR-018: Worker Profile & Verification Domain Boundaries

- **Status:** Proposed (FEAT-007)
- **Date:** 2027-01-02
- **Related:** ADR-002, ADR-004, ADR-006, ADR-012, FEAT-007 Threat Model

## Context
Legacy worker profile fields (`skills`, `skills_structured`, `portfolio`, `certificates`, `availability`) were stored directly on the `users` collection and mutated ad hoc inside `backend/app/routes/worker_routes.py`. This lacked domain invariants, multilingual skill taxonomy normalization, qualification expiry evaluation, private evidence isolation, and a human-reviewed verification workflow.

## Decision
1. **Dedicated `workers` Bounded Context:** Implement pure domain models, invariants, state machines, and repository protocols inside `backend/app/modules/workers/` with zero FastAPI, Starlette, PyMongo, or BSON imports (enforced by `tests/architecture/test_architecture_rules.py`).
2. **Additive Dedicated Collections:** Persist rich worker data in dedicated MongoDB collections (`worker_profiles`, `worker_verification_requests`, `worker_evidence_files`, `worker_profile_reports`, `worker_audit_logs`) keyed by `worker_user_id`.
3. **Backward-Compatible Sync:** Keep legacy `users` fields synchronized on worker profile/skill/availability writes and provide an idempotent, reversible backfill script (`migrate_worker_profiles.py --dry-run / --execute / --rollback`) so existing worker accounts, dashboards, recommendations, and legacy routes continue working seamlessly.
4. **Explicit Application & DI Layer:** Wire services through `backend/app/bootstrap/worker_providers.py` and expose routes on both root and `/api/v1` with explicit authorization policy dependencies.

## Consequences
- Clean separation between public profile projections, worker self-management, and `VERIFICATION_ADMIN` review operations.
- Legacy clients and existing tests remain compatible while new enterprise workflows gain strict domain invariants and atomic concurrency control.
