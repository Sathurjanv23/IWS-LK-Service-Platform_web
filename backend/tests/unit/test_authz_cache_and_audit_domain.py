"""Unit tests for AuthzAuditEvent redaction, deny sampler, and PolicyVersionedCache (Task 010)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from app.modules.authorization import (
    AuthorizationPolicyEngine,
    AuthzAuditEvent,
    AuthzAuditEventType,
    DenyAuditSampler,
    Permission,
    PolicyContext,
    PolicyPrincipal,
    PolicyVersionedCache,
    ResourceType,
    RoleId,
    redact_audit_metadata,
)
from app.shared.errors import ValidationError


def test_audit_event_redacts_secrets_and_bearer_tokens() -> None:
    engine = AuthorizationPolicyEngine()
    principal = PolicyPrincipal(user_id="worker-1", roles=(RoleId.WORKER,), policy_version=3)
    decision = engine.evaluate(principal, PolicyContext(permission=Permission.TASK_DELETE))

    event = AuthzAuditEvent.from_decision(
        decision,
        event_id="evt-100",
        resource_type=ResourceType.TASK,
        resource_id="task-9",
        correlation_id="req-xyz",
        metadata={
            "authorization_header": "Bearer secret-jwt-token-value",
            "password": "my-secret-password",
            "nested": {"refresh_token": "tok-123", "endpoint": "/tasks/task-9"},
            "method": "DELETE",
        },
        occurred_at=datetime(2026, 12, 25, 13, 0, tzinfo=timezone.utc),
    )
    record = event.to_record()
    assert record["event_type"] == AuthzAuditEventType.ACCESS_DENIED.value
    assert record["decision_outcome"] == "deny"
    assert record["correlation_id"] == "req-xyz"
    assert record["policy_version"] == 3
    assert record["metadata"]["authorization_header"] == "[REDACTED]"
    assert record["metadata"]["password"] == "[REDACTED]"
    assert record["metadata"]["nested"]["refresh_token"] == "[REDACTED]"
    assert record["metadata"]["nested"]["endpoint"] == "/tasks/task-9"
    assert record["metadata"]["method"] == "DELETE"

    direct = redact_audit_metadata({"note": "Bearer abc.def.ghi"})
    assert direct["note"] == "[REDACTED]"


def test_deny_audit_sampler_emits_first_then_samples_bursts() -> None:
    clock_now = [100.0]
    sampler = DenyAuditSampler(
        window_seconds=30.0,
        emit_every_n=3,
        clock=lambda: clock_now[0],
    )
    deny_event = AuthzAuditEvent(
        event_id="evt-1",
        event_type=AuthzAuditEventType.ACCESS_DENIED,
        actor_user_id="user-1",
        permission=Permission.TASK_DELETE.value,
        resource_id="task-1",
        decision_reason="denied_missing_permission",
    )
    mutation_event = AuthzAuditEvent(
        event_id="evt-mut",
        event_type=AuthzAuditEventType.GRANT_CREATED,
        actor_user_id="super-1",
    )

    assert sampler.should_emit(mutation_event) is True
    results = [sampler.should_emit(deny_event) for _ in range(6)]
    assert results == [True, False, True, False, False, True]

    clock_now[0] = 135.0
    assert sampler.should_emit(deny_event) is True


def test_policy_versioned_cache_invalidates_on_version_bump_and_ttl() -> None:
    clock_now = [50.0]
    cache: PolicyVersionedCache[PolicyPrincipal] = PolicyVersionedCache(
        ttl_seconds=15.0,
        max_entries=2,
        clock=lambda: clock_now[0],
    )
    p1 = PolicyPrincipal(user_id="u-1", roles=(RoleId.CLIENT,), policy_version=1)
    p2 = PolicyPrincipal(user_id="u-2", roles=(RoleId.BUSINESS,), policy_version=1)
    p3 = PolicyPrincipal(user_id="u-3", roles=(RoleId.WORKER,), policy_version=1)

    cache.set("u-1", p1, policy_version=1)
    assert cache.get("u-1", expected_policy_version=1) == p1

    # Policy version bump automatically invalidates stale cached snapshot
    assert cache.get("u-1", expected_policy_version=2) is None
    assert cache.stats()["version_invalidations"] == 1

    cache.set("u-1", p1, policy_version=2)
    clock_now[0] = 66.0
    assert cache.get("u-1", expected_policy_version=2) is None

    # Bounded capacity evicts oldest entry safely
    cache.set("u-2", p2, policy_version=2)
    clock_now[0] = 67.0
    cache.set("u-3", p3, policy_version=2)
    clock_now[0] = 68.0
    cache.set("u-1", p1, policy_version=2)
    assert cache.get("u-2", expected_policy_version=2) is None
    assert cache.get("u-1", expected_policy_version=2) == p1

    cache.invalidate_user("u-1")
    assert cache.get("u-1", expected_policy_version=2) is None
    cache.invalidate_all()
    assert cache.stats()["size"] == 0


def test_audit_and_cache_validation_fail_closed() -> None:
    with pytest.raises(ValidationError):
        AuthzAuditEvent(event_id="  ", event_type=AuthzAuditEventType.ACCESS_DENIED)
    with pytest.raises(ValidationError):
        DenyAuditSampler(window_seconds=0)
    with pytest.raises(ValidationError):
        PolicyVersionedCache(ttl_seconds=-1)
    with pytest.raises(ValidationError):
        PolicyVersionedCache().set("   ", "val", policy_version=1)
