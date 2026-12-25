"""Resource facts and pure relationship/ownership predicates for RBAC/ABAC."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterable, Optional

from app.modules.authorization.domain import ResourceType
from app.shared.errors import ValidationError


class RelationshipPredicate(str, Enum):
    """Supported relationship constraints verified against authoritative resource facts."""

    ANY = "any"
    SELF = "self"
    TASK_OWNER = "task_owner"
    ASSIGNED_WORKER = "assigned_worker"
    TASK_PARTICIPANT = "task_participant"
    CHAT_PARTICIPANT = "chat_participant"
    FILE_PARTICIPANT = "file_participant"
    ELIGIBLE_REVIEWER = "eligible_reviewer"
    ADMIN_OR_TASK_OWNER = "admin_or_task_owner"
    ADMIN_OR_TASK_PARTICIPANT = "admin_or_task_participant"
    ADMIN_OR_SELF = "admin_or_self"


def _clean_id(value: Optional[str]) -> Optional[str]:
    """Return trimmed non-blank identifier or ``None`` (fail closed on blank strings)."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _clean_id_set(values: Iterable[str]) -> frozenset[str]:
    """Normalize an iterable of identifiers, dropping ``None`` and blank entries."""
    cleaned: set[str] = set()
    for item in values:
        normalized = _clean_id(item)
        if normalized is not None:
            cleaned.add(normalized)
    return frozenset(cleaned)


@dataclass(frozen=True)
class ResourceFacts:
    """Server-authoritative resource attributes used by ownership predicates."""

    resource_type: Optional[ResourceType] = None
    resource_id: Optional[str] = None
    owner_id: Optional[str] = None
    target_user_id: Optional[str] = None
    assigned_worker_id: Optional[str] = None
    participant_ids: frozenset[str] = frozenset()
    eligible_reviewer_ids: frozenset[str] = frozenset()
    organization_id: Optional[str] = None
    task_status: Optional[str] = None
    is_public: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "resource_id", _clean_id(self.resource_id))
        object.__setattr__(self, "owner_id", _clean_id(self.owner_id))
        object.__setattr__(self, "target_user_id", _clean_id(self.target_user_id))
        object.__setattr__(self, "assigned_worker_id", _clean_id(self.assigned_worker_id))
        object.__setattr__(self, "participant_ids", _clean_id_set(self.participant_ids))
        object.__setattr__(
            self,
            "eligible_reviewer_ids",
            _clean_id_set(self.eligible_reviewer_ids),
        )
        object.__setattr__(self, "organization_id", _clean_id(self.organization_id))
        object.__setattr__(self, "task_status", _clean_id(self.task_status))


def is_self(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` only when a non-blank actor matches ``target_user_id`` (or ``owner_id``)."""
    actor = _clean_id(actor_id)
    if actor is None:
        return False
    target = facts.target_user_id if facts.target_user_id is not None else facts.owner_id
    return target is not None and actor == target


def is_owner(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` only when a non-blank actor owns the resource."""
    actor = _clean_id(actor_id)
    return actor is not None and facts.owner_id is not None and actor == facts.owner_id


def is_assigned_worker(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` only when a non-blank actor is the assigned worker."""
    actor = _clean_id(actor_id)
    return (
        actor is not None
        and facts.assigned_worker_id is not None
        and actor == facts.assigned_worker_id
    )


def is_task_participant(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` when the actor is task owner, assigned worker, or listed participant."""
    actor = _clean_id(actor_id)
    if actor is None:
        return False
    return (
        is_owner(actor, facts)
        or is_assigned_worker(actor, facts)
        or actor in facts.participant_ids
    )


def is_chat_participant(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` when the actor participates in the task or chat conversation."""
    actor = _clean_id(actor_id)
    if actor is None:
        return False
    return (
        actor in facts.participant_ids
        or is_owner(actor, facts)
        or is_assigned_worker(actor, facts)
    )


def is_file_participant(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` for explicitly public files or authorized owners/participants."""
    if facts.is_public:
        return True
    actor = _clean_id(actor_id)
    if actor is None:
        return False
    return (
        is_owner(actor, facts)
        or is_self(actor, facts)
        or is_assigned_worker(actor, facts)
        or actor in facts.participant_ids
    )


def is_eligible_reviewer(actor_id: Optional[str], facts: ResourceFacts) -> bool:
    """Return ``True`` only when the actor may review a completed engagement (no self-reviews)."""
    actor = _clean_id(actor_id)
    if actor is None:
        return False
    if facts.target_user_id is not None and actor == facts.target_user_id:
        return False
    if facts.eligible_reviewer_ids:
        return actor in facts.eligible_reviewer_ids
    if not is_task_participant(actor, facts):
        return False
    return facts.task_status is not None and facts.task_status.lower() == "completed"


_ADMIN_BYPASS_PREDICATES: frozenset[RelationshipPredicate] = frozenset(
    {
        RelationshipPredicate.ADMIN_OR_TASK_OWNER,
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
        RelationshipPredicate.ADMIN_OR_SELF,
    }
)

_PREDICATE_EVALUATORS: dict[
    RelationshipPredicate, Callable[[Optional[str], ResourceFacts], bool]
] = {
    RelationshipPredicate.SELF: is_self,
    RelationshipPredicate.TASK_OWNER: is_owner,
    RelationshipPredicate.ASSIGNED_WORKER: is_assigned_worker,
    RelationshipPredicate.TASK_PARTICIPANT: is_task_participant,
    RelationshipPredicate.CHAT_PARTICIPANT: is_chat_participant,
    RelationshipPredicate.FILE_PARTICIPANT: is_file_participant,
    RelationshipPredicate.ELIGIBLE_REVIEWER: is_eligible_reviewer,
    RelationshipPredicate.ADMIN_OR_TASK_OWNER: is_owner,
    RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT: is_task_participant,
    RelationshipPredicate.ADMIN_OR_SELF: is_self,
}


def satisfies_relationship(
    predicate: RelationshipPredicate,
    *,
    actor_id: Optional[str],
    facts: Optional[ResourceFacts] = None,
    is_admin: bool = False,
) -> bool:
    """Evaluate a relationship predicate fail-closed using verified resource facts."""
    if not isinstance(predicate, RelationshipPredicate):
        raise ValidationError(f"Unsupported relationship predicate: {predicate!r}")
    if predicate == RelationshipPredicate.ANY:
        return True
    if is_admin and predicate in _ADMIN_BYPASS_PREDICATES:
        return True
    if facts is None:
        return False
    evaluator = _PREDICATE_EVALUATORS[predicate]
    return evaluator(actor_id, facts)
