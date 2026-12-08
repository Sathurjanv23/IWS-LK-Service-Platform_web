"""Integration tests for idempotency store, optimistic concurrency CAS, and conditional assignment race."""

import mongomock
import pytest

from app.infrastructure.database.consistency import (
    MongoIdempotencyStore,
    atomic_versioned_update,
    execute_idempotent,
)
from app.infrastructure.database.repositories import MongoTaskRepository
from app.modules.jobs.application import TaskApplicationService
from app.modules.jobs.domain import TaskStatus
from app.shared.context import ActorContext
from app.shared.errors import ConflictError
from app.infrastructure.database.repositories import MongoApplicationRepository


def test_idempotency_replay_and_payload_mismatch_conflict():
    db = mongomock.MongoClient().db
    store = MongoIdempotencyStore(db)
    store.ensure_indexes()

    calls = {"count": 0}

    def _run():
        calls["count"] += 1
        return {"created_id": "task-123"}

    first = execute_idempotent(store, scope="create_task", key="req-abc", payload={"title": "Fix sink"}, handler=_run)
    second = execute_idempotent(store, scope="create_task", key="req-abc", payload={"title": "Fix sink"}, handler=_run)
    assert first == second == {"created_id": "task-123"}
    assert calls["count"] == 1

    with pytest.raises(ConflictError):
        execute_idempotent(store, scope="create_task", key="req-abc", payload={"title": "Different"}, handler=_run)


def test_optimistic_version_cas_and_assignment_race():
    db = mongomock.MongoClient().db
    oid = db["tasks"].insert_one({"title": "AC Repair", "status": "OPEN", "client_id": "c1", "version": 1}).inserted_id

    updated = atomic_versioned_update(db, "tasks", str(oid), expected_version=1, updates={"title": "AC Repair v2"})
    assert updated["version"] == 2
    with pytest.raises(ConflictError):
        atomic_versioned_update(db, "tasks", str(oid), expected_version=1, updates={"title": "Stale write"})

    # Concurrent task acceptance simulation
    svc = TaskApplicationService(MongoTaskRepository(db), MongoApplicationRepository(db))
    client = ActorContext(user_id="c1", role="CLIENT")
    assigned = svc.transition_task_status(client, str(oid), TaskStatus.ASSIGNED, assigned_worker_id="w1")
    assert assigned["status"] == "ASSIGNED"
    with pytest.raises(ConflictError):
        svc.transition_task_status(client, str(oid), TaskStatus.ASSIGNED, assigned_worker_id="w2")
