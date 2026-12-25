"""Unit tests for resource facts and pure ownership/relationship predicates (Task 007)."""

from __future__ import annotations

import pytest
from app.modules.authorization import (
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
    is_assigned_worker,
    is_chat_participant,
    is_eligible_reviewer,
    is_file_participant,
    is_owner,
    is_self,
    is_task_participant,
    satisfies_relationship,
)
from app.shared.errors import ValidationError


def test_blank_and_whitespace_identifiers_fail_closed() -> None:
    facts = ResourceFacts(
        resource_type=ResourceType.TASK,
        resource_id="   ",
        owner_id="   ",
        target_user_id="",
        assigned_worker_id="  \t  ",
        participant_ids=frozenset({"", "   ", "user-2"}),
        eligible_reviewer_ids=frozenset({"   "}),
    )
    assert facts.resource_id is None
    assert facts.owner_id is None
    assert facts.target_user_id is None
    assert facts.assigned_worker_id is None
    assert facts.participant_ids == frozenset({"user-2"})
    assert facts.eligible_reviewer_ids == frozenset()

    for blank in (None, "", "   ", "\n"):
        assert is_self(blank, facts) is False
        assert is_owner(blank, facts) is False
        assert is_assigned_worker(blank, facts) is False
        assert is_task_participant(blank, facts) is False
        assert is_chat_participant(blank, facts) is False
        assert is_file_participant(blank, facts) is False
        assert is_eligible_reviewer(blank, facts) is False


def test_self_prefers_target_user_id_and_falls_back_to_owner() -> None:
    explicit_target = ResourceFacts(owner_id="owner-1", target_user_id="target-2")
    assert is_self("target-2", explicit_target) is True
    assert is_self("owner-1", explicit_target) is False

    owner_fallback = ResourceFacts(owner_id="owner-1")
    assert is_self("owner-1", owner_fallback) is True
    assert is_self(" owner-1 ", owner_fallback) is True
    assert is_self("other", owner_fallback) is False


def test_task_and_chat_participation_predicates() -> None:
    facts = ResourceFacts(
        resource_type=ResourceType.TASK,
        resource_id="task-100",
        owner_id="client-1",
        assigned_worker_id="worker-9",
        participant_ids=frozenset({"applicant-3"}),
    )
    assert is_owner("client-1", facts) is True
    assert is_owner("worker-9", facts) is False
    assert is_assigned_worker("worker-9", facts) is True
    assert is_assigned_worker("client-1", facts) is False

    for allowed in ("client-1", "worker-9", "applicant-3"):
        assert is_task_participant(allowed, facts) is True
        assert is_chat_participant(allowed, facts) is True

    assert is_task_participant("stranger-7", facts) is False
    assert is_chat_participant("stranger-7", facts) is False


def test_file_participant_distinguishes_public_and_private_assets() -> None:
    private_kyc = ResourceFacts(
        resource_type=ResourceType.FILE,
        resource_id="kyc-1",
        owner_id="worker-1",
        is_public=False,
    )
    assert is_file_participant("worker-1", private_kyc) is True
    assert is_file_participant("stranger", private_kyc) is False
    assert is_file_participant(None, private_kyc) is False

    public_photo = ResourceFacts(
        resource_type=ResourceType.FILE,
        resource_id="avatar-1",
        owner_id="worker-1",
        is_public=True,
    )
    assert is_file_participant("stranger", public_photo) is True
    assert is_file_participant(None, public_photo) is True


def test_eligible_reviewer_requires_completed_task_or_explicit_list_and_blocks_self_review() -> None:
    pending_task = ResourceFacts(
        resource_type=ResourceType.REVIEW,
        owner_id="client-1",
        assigned_worker_id="worker-1",
        target_user_id="worker-1",
        task_status="In Progress",
    )
    assert is_eligible_reviewer("client-1", pending_task) is False

    completed_task = ResourceFacts(
        resource_type=ResourceType.REVIEW,
        owner_id="client-1",
        assigned_worker_id="worker-1",
        target_user_id="worker-1",
        task_status="Completed",
    )
    assert is_eligible_reviewer("client-1", completed_task) is True
    assert is_eligible_reviewer("worker-1", completed_task) is False
    assert is_eligible_reviewer("stranger", completed_task) is False

    explicit = ResourceFacts(
        resource_type=ResourceType.REVIEW,
        eligible_reviewer_ids=frozenset({"client-1"}),
        target_user_id="worker-1",
    )
    assert is_eligible_reviewer("client-1", explicit) is True
    assert is_eligible_reviewer("worker-1", explicit) is False


def test_satisfies_relationship_admin_bypass_and_fail_closed_defaults() -> None:
    task_facts = ResourceFacts(owner_id="client-1", assigned_worker_id="worker-1")

    assert satisfies_relationship(RelationshipPredicate.ANY, actor_id=None, facts=None) is True
    assert satisfies_relationship(RelationshipPredicate.TASK_OWNER, actor_id="client-1", facts=None) is False
    assert (
        satisfies_relationship(
            RelationshipPredicate.TASK_OWNER,
            actor_id="admin-1",
            facts=task_facts,
            is_admin=True,
        )
        is False
    )

    for admin_predicate in (
        RelationshipPredicate.ADMIN_OR_TASK_OWNER,
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
        RelationshipPredicate.ADMIN_OR_SELF,
    ):
        assert (
            satisfies_relationship(
                admin_predicate,
                actor_id="admin-1",
                facts=None,
                is_admin=True,
            )
            is True
        )
        assert (
            satisfies_relationship(
                admin_predicate,
                actor_id="stranger",
                facts=task_facts,
                is_admin=False,
            )
            is False
        )

    assert (
        satisfies_relationship(
            RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
            actor_id="worker-1",
            facts=task_facts,
            is_admin=False,
        )
        is True
    )
    assert (
        satisfies_relationship(
            RelationshipPredicate.ADMIN_OR_SELF,
            actor_id="client-1",
            facts=task_facts,
            is_admin=False,
        )
        is True
    )

    with pytest.raises(ValidationError):
        satisfies_relationship("bogus", actor_id="client-1", facts=task_facts)  # type: ignore[arg-type]
