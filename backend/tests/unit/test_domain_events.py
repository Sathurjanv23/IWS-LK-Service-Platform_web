"""Unit tests for domain event contracts, dispatcher, and service event emission."""

import pytest
from app.infrastructure.messaging import InMemoryEventDispatcher, RecordingTestEventPublisher
from app.modules.jobs.application import CreateTaskCommand, SubmitApplicationCommand, TaskApplicationService
from app.modules.jobs.domain import TaskStatus
from app.shared.context import ActorContext
from app.shared.events import DomainEvent
from tests.unit.test_application_services import InMemoryAppRepo, InMemoryTaskRepo


def test_domain_event_validation_and_dispatcher():
    with pytest.raises(ValueError):
        DomainEvent(event_type="", aggregate_id="t1", payload={})

    dispatcher = InMemoryEventDispatcher()
    received = []
    dispatcher.register("jobs.task_created", lambda ev: received.append(ev))
    ev = DomainEvent(event_type="jobs.task_created", aggregate_id="t1", payload={"category": "IT"})
    dispatcher.publish(ev)
    assert len(received) == 1 and received[0].aggregate_id == "t1"


def test_task_service_emits_events_to_recording_publisher():
    publisher = RecordingTestEventPublisher()
    svc = TaskApplicationService(InMemoryTaskRepo(), InMemoryAppRepo(), event_publisher=publisher)
    client = ActorContext(user_id="c1", role="CLIENT")
    worker = ActorContext(user_id="w1", role="WORKER")

    t = svc.create_task(client, CreateTaskCommand(title="Fix AC", description="Gas refill", category="AC Repair", district="Colombo"))
    svc.submit_application(worker, SubmitApplicationCommand(task_id=t["id"], proposed_price_lkr=4000))
    svc.transition_task_status(client, t["id"], TaskStatus.ASSIGNED, assigned_worker_id="w1")

    assert [e.event_type for e in publisher.events] == [
        "jobs.task_created",
        "jobs.application_submitted",
        "jobs.task_status_changed",
    ]
