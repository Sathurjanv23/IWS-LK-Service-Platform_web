"""Unit tests for shared kernel primitives and domain invariants."""

import pytest
from app.modules.identity.domain import AccountStatus, UserEntity, UserRole
from app.modules.jobs.domain import TaskEntity, TaskStatus
from app.shared.clock import UtcClock
from app.shared.errors import AuthorizationError, InvalidStateTransitionError, ValidationError
from app.shared.identifiers import EntityId
from app.shared.pagination import PageRequest, PageResult


def test_shared_kernel_primitives():
    eid = EntityId("  abc-123  ")
    assert str(eid) == "abc-123"
    with pytest.raises(ValueError):
        EntityId("   ")

    req = PageRequest(page=2, page_size=25)
    assert req.offset == 25
    with pytest.raises(ValueError):
        PageRequest(page=1, page_size=500)

    res = PageResult(items=["a", "b"], total=51, page=1, page_size=25)
    assert res.total_pages == 3
    assert UtcClock().now().tzinfo is not None


def test_user_entity_invariants():
    user = UserEntity(id="u1", email="u@x.lk", first_name="A", last_name="B", role=UserRole.CLIENT)
    user.ensure_active()
    user.update_profile(first_name=" Updated ")
    assert user.first_name == "Updated"
    with pytest.raises(ValidationError):
        user.update_profile(first_name="  ")

    suspended = UserEntity(
        id="u2", email="s@x.lk", first_name="S", last_name="U",
        role=UserRole.CLIENT, status=AccountStatus.SUSPENDED,
    )
    with pytest.raises(AuthorizationError):
        suspended.ensure_active()


def test_task_lifecycle_transitions_and_ownership():
    task = TaskEntity(
        id="t1", title="Fix pipe", description="Kitchen sink",
        category="Plumbing", district="Colombo", client_id="c1", budget_lkr=3500,
    )
    with pytest.raises(AuthorizationError):
        task.assign_worker("w1", actor_id="other_user")

    task.assign_worker("w1", actor_id="c1")
    assert task.status == TaskStatus.ASSIGNED
    assert task.assigned_worker_id == "w1"

    task.transition_to(TaskStatus.IN_PROGRESS)
    task.transition_to(TaskStatus.COMPLETED)
    with pytest.raises(InvalidStateTransitionError):
        task.transition_to(TaskStatus.OPEN)
