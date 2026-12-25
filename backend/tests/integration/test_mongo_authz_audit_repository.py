"""Integration tests for MongoAuthzAuditRepository and fail-safe AuthzAuditLogger (Task 014)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.infrastructure.database.repositories import MongoAuthzAuditRepository
from app.infrastructure.observability import (
    AuthzAuditLogger,
    reset_correlation_id,
    set_correlation_id,
)
from app.modules.authorization import (
    AuthorizationAuditRepository,
    AuthorizationPolicyEngine,
    AuthzAuditEventType,
    AuthzAuditQuery,
    DenyAuditSampler,
    Permission,
    PolicyContext,
    PolicyPrincipal,
    ResourceType,
    RoleId,
)


def test_mongo_authz_audit_repository_redaction_and_scoped_reads(isolated_mongo_db) -> None:
    repo = MongoAuthzAuditRepository(isolated_mongo_db)
    assert isinstance(repo, AuthorizationAuditRepository)

    now = datetime(2026, 12, 25, 15, 0, tzinfo=timezone.utc)
    repo.append_event(
        {
            "event_id": "evt-u1",
            "event_type": "access_denied",
            "occurred_at": now,
            "actor_user_id": "u-1",
            "target_user_id": "u-1",
            "permission": Permission.ADMIN_ACCOUNT_LIST.value,
            "decision_outcome": "deny",
            "correlation_id": "cid-u1",
            "metadata": {"token": "secret-jwt", "path": "/admin/admins"},
        }
    )
    repo.append_event(
        {
            "event_id": "evt-u2",
            "event_type": "access_denied",
            "occurred_at": now + timedelta(seconds=10),
            "actor_user_id": "u-2",
            "target_user_id": "u-3",
            "permission": Permission.TASK_DELETE.value,
            "decision_outcome": "deny",
            "correlation_id": "cid-u2",
        }
    )

    assert repo.count_events(AuthzAuditQuery()) == 2
    u1_records = repo.query_scoped_events(AuthzAuditQuery(), viewer_user_id="u-1", is_admin=False)
    assert [row["event_id"] for row in u1_records] == ["evt-u1"]
    assert u1_records[0]["metadata"]["token"] == "[REDACTED]"
    assert u1_records[0]["expires_at"] > u1_records[0]["occurred_at"]

    # Blank viewer without admin role fails closed to empty tuple
    assert repo.query_scoped_events(AuthzAuditQuery(), viewer_user_id="  ", is_admin=False) == ()

    # Admin sees all records newest first
    admin_records = repo.query_scoped_events(AuthzAuditQuery(), viewer_user_id="admin-1", is_admin=True)
    assert [row["event_id"] for row in admin_records] == ["evt-u2", "evt-u1"]


def test_authz_audit_logger_uses_correlation_id_samples_denies_and_is_failsafe(
    isolated_mongo_db,
) -> None:
    repo = MongoAuthzAuditRepository(isolated_mongo_db)
    sampler = DenyAuditSampler(window_seconds=60.0, emit_every_n=5)
    audit_logger = AuthzAuditLogger(repo, sampler=sampler)

    engine = AuthorizationPolicyEngine()
    worker = PolicyPrincipal(user_id="worker-9", roles=(RoleId.WORKER,), policy_version=2)
    deny_decision = engine.evaluate(worker, PolicyContext(permission=Permission.TASK_DELETE))

    token = set_correlation_id("cid-test-999")
    try:
        eid1 = audit_logger.log_decision(
            deny_decision,
            resource_type=ResourceType.TASK,
            resource_id="task-42",
            metadata={"authorization": "Bearer leaked-secret", "method": "DELETE"},
        )
        eid2 = audit_logger.log_decision(
            deny_decision,
            resource_type=ResourceType.TASK,
            resource_id="task-42",
        )
        mut_id = audit_logger.log_mutation(
            event_type=AuthzAuditEventType.GRANT_CREATED,
            actor_user_id="super-1",
            target_user_id="worker-9",
            matched_role=RoleId.SUPPORT_ADMIN.value,
            matched_grant_id="g-50",
            policy_version=3,
        )
    finally:
        reset_correlation_id(token)

    assert eid1 is not None
    assert eid2 is None  # Suppressed duplicate within sampling window
    assert mut_id is not None

    stored = repo.query_events(AuthzAuditQuery(correlation_id="cid-test-999"))
    assert len(stored) == 2
    deny_row = next(r for r in stored if r["event_id"] == eid1)
    assert deny_row["metadata"]["authorization"] == "[REDACTED]"

    # Repository failure must never raise into request handler
    class BrokenRepo:
        def append_event(self, event) -> str:
            raise RuntimeError("mongo offline")

        def query_events(self, query):
            return ()

        def count_events(self, query) -> int:
            return 0

    failsafe_logger = AuthzAuditLogger(BrokenRepo())
    assert failsafe_logger.log_decision(deny_decision) is None
