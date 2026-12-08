"""Pure unit tests for IdentityProfileService and TaskApplicationService (no FastAPI/MongoDB)."""

import pytest
from app.modules.identity.application import IdentityProfileService, UpdateUserProfileCommand
from app.modules.jobs.application import CreateTaskCommand, SubmitApplicationCommand, TaskApplicationService
from app.modules.jobs.domain import TaskStatus
from app.shared.context import ActorContext
from app.shared.errors import AuthorizationError, InvalidStateTransitionError
from app.shared.pagination import PageRequest, PageResult


class InMemoryUserRepo:
    def __init__(self) -> None:
        self.data = {
            "c1": {"id": "c1", "email": "c@iws.lk", "first_name": "A", "last_name": "B", "password": "secret", "status": "Active"},
        }

    def get_by_id(self, user_id: str):
        return self.data.get(user_id)

    def get_by_email(self, email: str):
        return next((u for u in self.data.values() if u["email"] == email), None)

    def update_profile(self, user_id: str, fields):
        if user_id in self.data:
            self.data[user_id].update(fields)
            return self.data[user_id]
        return None


class InMemoryTaskRepo:
    def __init__(self) -> None:
        self.tasks = {}
        self.seq = 0

    def get_by_id(self, task_id: str):
        return self.tasks.get(task_id)

    def list_available(self, *, category=None, district=None, urgency=None, search=None, page=PageRequest()):
        items = [t for t in self.tasks.values() if t["status"] == "OPEN"]
        return PageResult(items=items, total=len(items), page=page.page, page_size=page.page_size)

    def create(self, doc):
        self.seq += 1
        item = dict(doc, id=f"t{self.seq}")
        self.tasks[item["id"]] = item
        return item

    def conditional_status_update(self, task_id, *, expected_status, new_status, extra_fields=None):
        t = self.tasks.get(task_id)
        if not t or t["status"] != expected_status:
            return None
        t["status"] = new_status
        if extra_fields:
            t.update(extra_fields)
        return t


class InMemoryAppRepo:
    def __init__(self) -> None:
        self.apps = []

    def get_by_id(self, application_id: str):
        return next((a for a in self.apps if a["id"] == application_id), None)

    def create(self, doc):
        item = dict(doc, id=f"a{len(self.apps)+1}")
        self.apps.append(item)
        return item

    def list_by_task(self, task_id: str):
        return [a for a in self.apps if a["task_id"] == task_id]


def test_identity_profile_service_sanitizes_secrets_and_updates():
    svc = IdentityProfileService(InMemoryUserRepo())
    actor = ActorContext(user_id="c1", role="CLIENT")
    profile = svc.get_profile(actor)
    assert "password" not in profile
    updated = svc.update_profile(actor, UpdateUserProfileCommand(first_name=" Nimal "))
    assert updated["first_name"] == "Nimal"


def test_task_application_service_workflow_and_authorization():
    svc = TaskApplicationService(InMemoryTaskRepo(), InMemoryAppRepo())
    client_actor = ActorContext(user_id="c1", role="CLIENT")
    worker_actor = ActorContext(user_id="w1", role="WORKER")
    stranger_actor = ActorContext(user_id="s1", role="CLIENT")

    with pytest.raises(AuthorizationError):
        svc.create_task(worker_actor, CreateTaskCommand(title="T", description="D", category="IT", district="Colombo"))

    task = svc.create_task(client_actor, CreateTaskCommand(title="Build API", description="FastAPI", category="IT", district="Colombo", budget_lkr=5000))
    assert svc.list_available_tasks().total == 1

    with pytest.raises(AuthorizationError):
        svc.submit_application(client_actor, SubmitApplicationCommand(task_id=task["id"], proposed_price_lkr=4500))

    app_doc = svc.submit_application(worker_actor, SubmitApplicationCommand(task_id=task["id"], proposed_price_lkr=4500))
    assert app_doc["worker_id"] == "w1"

    with pytest.raises(AuthorizationError):
        svc.transition_task_status(stranger_actor, task["id"], TaskStatus.ASSIGNED, assigned_worker_id="w1")

    assigned = svc.transition_task_status(client_actor, task["id"], TaskStatus.ASSIGNED, assigned_worker_id="w1")
    assert assigned["status"] == "ASSIGNED"

    with pytest.raises(InvalidStateTransitionError):
        svc.transition_task_status(client_actor, task["id"], TaskStatus.OPEN)
