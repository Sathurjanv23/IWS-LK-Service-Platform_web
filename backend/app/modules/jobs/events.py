"""Typed domain events for the Jobs & Applications bounded context."""

from app.shared.events import DomainEvent


def task_created_event(task_id: str, *, client_id: str, category: str, district: str) -> DomainEvent:
    return DomainEvent(
        event_type="jobs.task_created",
        aggregate_id=task_id,
        payload={"client_id": client_id, "category": category, "district": district},
    )


def application_submitted_event(application_id: str, *, task_id: str, worker_id: str) -> DomainEvent:
    return DomainEvent(
        event_type="jobs.application_submitted",
        aggregate_id=application_id,
        payload={"task_id": task_id, "worker_id": worker_id},
    )


def task_status_changed_event(task_id: str, *, from_status: str, to_status: str) -> DomainEvent:
    return DomainEvent(
        event_type="jobs.task_status_changed",
        aggregate_id=task_id,
        payload={"from_status": from_status, "to_status": to_status},
    )
