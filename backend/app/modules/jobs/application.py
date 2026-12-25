"""Application use cases for Task Creation, Discovery, Applications, and Lifecycle Transitions."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.modules.authorization import (
    AuthorizationPolicyEngine,
    Permission,
    PolicyContext,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
)
from app.modules.jobs.domain import ALLOWED_TASK_TRANSITIONS, TaskStatus
from app.modules.jobs.events import (
    application_submitted_event,
    task_created_event,
    task_status_changed_event,
)
from app.modules.jobs.repositories import ApplicationRepository, TaskRepository
from app.shared.clock import Clock, UtcClock
from app.shared.context import ActorContext
from app.shared.errors import (
    AuthorizationError,
    ConflictError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from app.shared.events import EventPublisher
from app.shared.pagination import PageRequest, PageResult


@dataclass(frozen=True)
class CreateTaskCommand:
    title: str
    description: str
    category: str
    district: str
    town: str = ""
    budget_lkr: float = 0.0
    urgency: str = "MEDIUM"


@dataclass(frozen=True)
class SubmitApplicationCommand:
    task_id: str
    proposed_price_lkr: float
    message: str = ""


class TaskApplicationService:
    def __init__(
        self,
        task_repo: TaskRepository,
        application_repo: ApplicationRepository,
        clock: Optional[Clock] = None,
        event_publisher: Optional[EventPublisher] = None,
    ) -> None:
        self._tasks = task_repo
        self._apps = application_repo
        self._clock = clock or UtcClock()
        self._events = event_publisher
        self._policy_engine = AuthorizationPolicyEngine()

    @staticmethod
    def _principal_from_actor(actor: ActorContext) -> PolicyPrincipal:
        return PolicyPrincipal.from_legacy_user(
            user_id=actor.user_id,
            role=actor.role,
            admin_role=actor.admin_role,
            account_status=actor.status,
            policy_version=actor.policy_version,
            recent_auth_verified=actor.recent_auth_verified,
        )

    def create_task(self, actor: ActorContext, cmd: CreateTaskCommand) -> Dict[str, Any]:
        self._policy_engine.enforce(
            self._principal_from_actor(actor),
            PolicyContext(permission=Permission.TASK_CREATE),
        )
        if not cmd.title.strip():
            raise ValidationError("Task title cannot be empty")
        if cmd.budget_lkr < 0:
            raise ValidationError("Budget cannot be negative")
        now = self._clock.now()
        created = self._tasks.create({
            "title": cmd.title.strip(),
            "description": cmd.description.strip(),
            "category": cmd.category.strip(),
            "district": cmd.district.strip(),
            "town": cmd.town.strip(),
            "budget_lkr": cmd.budget_lkr,
            "urgency": cmd.urgency.strip().upper(),
            "status": TaskStatus.OPEN.value,
            "client_id": actor.user_id,
            "created_at": now,
            "updated_at": now,
        })
        if self._events:
            self._events.publish(
                task_created_event(
                    str(created["id"]),
                    client_id=actor.user_id,
                    category=created["category"],
                    district=created["district"],
                )
            )
        return created

    def list_available_tasks(
        self,
        *,
        category: Optional[str] = None,
        district: Optional[str] = None,
        urgency: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[Dict[str, Any]]:
        return self._tasks.list_available(
            category=category,
            district=district,
            urgency=urgency,
            search=search,
            page=PageRequest(page=page, page_size=page_size),
        )

    def submit_application(self, actor: ActorContext, cmd: SubmitApplicationCommand) -> Dict[str, Any]:
        self._policy_engine.enforce(
            self._principal_from_actor(actor),
            PolicyContext(permission=Permission.APPLICATION_APPLY),
        )
        task = self._tasks.get_by_id(cmd.task_id)
        if not task:
            raise NotFoundError("Task not found")
        if task.get("status") != TaskStatus.OPEN.value:
            raise InvalidStateTransitionError("Task is not open for applications")
        if task.get("client_id") == actor.user_id:
            raise AuthorizationError("Clients cannot apply to their own task")
        if cmd.proposed_price_lkr < 0:
            raise ValidationError("Proposed price cannot be negative")
        created_app = self._apps.create({
            "task_id": cmd.task_id,
            "worker_id": actor.user_id,
            "client_id": task.get("client_id", ""),
            "proposed_price_lkr": cmd.proposed_price_lkr,
            "message": cmd.message.strip(),
            "status": "PENDING",
            "created_at": self._clock.now(),
        })
        if self._events:
            self._events.publish(
                application_submitted_event(
                    str(created_app["id"]),
                    task_id=cmd.task_id,
                    worker_id=actor.user_id,
                )
            )
        return created_app

    def transition_task_status(
        self,
        actor: ActorContext,
        task_id: str,
        target_status: TaskStatus,
        *,
        assigned_worker_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        task = self._tasks.get_by_id(task_id)
        if not task:
            raise NotFoundError("Task not found")

        principal = self._principal_from_actor(actor)
        facts = ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        )
        if target_status == TaskStatus.PENDING_APPROVAL:
            self._policy_engine.enforce(
                principal,
                PolicyContext(
                    permission=Permission.TASK_COMPLETE,
                    relationship=RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
                    facts=facts,
                ),
            )
        elif target_status == TaskStatus.CANCELLED:
            self._policy_engine.enforce(
                principal,
                PolicyContext(
                    permission=Permission.TASK_CANCEL,
                    relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
                    facts=facts,
                ),
            )
        elif target_status == TaskStatus.DISPUTED:
            self._policy_engine.enforce(
                principal,
                PolicyContext(
                    permission=Permission.DISPUTE_CREATE,
                    relationship=RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
                    facts=facts,
                ),
            )
        else:
            decision = self._policy_engine.evaluate_any(
                principal,
                (
                    PolicyContext(
                        permission=Permission.TASK_ACCEPT,
                        relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
                        facts=facts,
                    ),
                    PolicyContext(
                        permission=Permission.TASK_COMPLETE,
                        relationship=RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
                        facts=facts,
                    ),
                    PolicyContext(
                        permission=Permission.TASK_MANAGE,
                        relationship=RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
                        facts=facts,
                    ),
                    PolicyContext(
                        permission=Permission.APPLICATION_ACCEPT,
                        relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
                        facts=facts,
                    ),
                    PolicyContext(
                        permission=Permission.TASK_UPDATE,
                        relationship=RelationshipPredicate.ADMIN_OR_TASK_OWNER,
                        facts=facts,
                    ),
                ),
            )
            if not decision.allowed:
                raise AuthorizationError(decision.detail)

        current_status = TaskStatus(str(task.get("status", "OPEN")).upper())
        if target_status not in ALLOWED_TASK_TRANSITIONS.get(current_status, set()):
            raise InvalidStateTransitionError(
                f"Invalid transition from {current_status.value} to {target_status.value}"
            )
        extra = {"assigned_worker_id": assigned_worker_id} if assigned_worker_id else None
        updated = self._tasks.conditional_status_update(
            task_id,
            expected_status=current_status.value,
            new_status=target_status.value,
            extra_fields=extra,
        )
        if not updated:
            raise ConflictError("Task status changed concurrently; please retry")
        if self._events:
            self._events.publish(
                task_status_changed_event(
                    task_id,
                    from_status=current_status.value,
                    to_status=target_status.value,
                )
            )
        return updated
