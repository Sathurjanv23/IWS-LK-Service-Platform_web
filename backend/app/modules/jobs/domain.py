"""Pure Jobs & Applications domain entities and task lifecycle invariants."""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Set

from app.shared.errors import AuthorizationError, InvalidStateTransitionError, ValidationError


class TaskStatus(str, Enum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    DISPUTED = "DISPUTED"


ALLOWED_TASK_TRANSITIONS: Dict[TaskStatus, Set[TaskStatus]] = {
    TaskStatus.OPEN: {TaskStatus.ASSIGNED, TaskStatus.CANCELLED},
    TaskStatus.ASSIGNED: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED, TaskStatus.DISPUTED},
    TaskStatus.IN_PROGRESS: {TaskStatus.PENDING_APPROVAL, TaskStatus.COMPLETED, TaskStatus.DISPUTED, TaskStatus.CANCELLED},
    TaskStatus.PENDING_APPROVAL: {TaskStatus.COMPLETED, TaskStatus.DISPUTED},
    TaskStatus.DISPUTED: {TaskStatus.COMPLETED, TaskStatus.CANCELLED},
    TaskStatus.COMPLETED: set(),
    TaskStatus.CANCELLED: set(),
}


@dataclass
class TaskEntity:
    id: str
    title: str
    description: str
    category: str
    district: str
    client_id: str
    status: TaskStatus = TaskStatus.OPEN
    assigned_worker_id: Optional[str] = None
    budget_lkr: float = 0.0

    def __post_init__(self) -> None:
        if not (self.title or "").strip():
            raise ValidationError("Task title cannot be empty")
        if self.budget_lkr < 0:
            raise ValidationError("Task budget cannot be negative")

    def assign_worker(self, worker_id: str, *, actor_id: str) -> None:
        if actor_id != self.client_id:
            raise AuthorizationError("Only the task owner may assign a worker")
        self.transition_to(TaskStatus.ASSIGNED)
        self.assigned_worker_id = worker_id

    def transition_to(self, target: TaskStatus) -> None:
        allowed = ALLOWED_TASK_TRANSITIONS.get(self.status, set())
        if target not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition task from {self.status.value} to {target.value}"
            )
        self.status = target


@dataclass(frozen=True)
class ApplicationEntity:
    id: str
    task_id: str
    worker_id: str
    client_id: str
    proposed_price_lkr: float
    status: str = "PENDING"
