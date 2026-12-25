"""Integration & service tests for applications, reviews, chat & notifications authz (Task 022)."""

from __future__ import annotations

import mongomock
import pytest
from app.bootstrap.app_factory import create_app
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.jobs.application import (
    CreateTaskCommand,
    SubmitApplicationCommand,
    TaskApplicationService,
)
from app.modules.jobs.domain import TaskStatus
from app.routes import application_routes, chat_routes, notification_routes, review_routes
from app.shared.context import ActorContext
from app.shared.errors import AuthorizationError
from app.utils import auth as auth_utils
from app.utils import helpers as helper_utils
from bson import ObjectId
from fastapi.testclient import TestClient


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "task022-authz-secret-key-at-least-64-characters-long-padding",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )
    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(helper_utils, "users_collection", db["users"])
    monkeypatch.setattr(helper_utils, "notifications_collection", db["notifications"])
    monkeypatch.setattr("app.database.reviews_collection", db["reviews"])
    monkeypatch.setattr(application_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(application_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(review_routes, "reviews_collection", db["reviews"])
    monkeypatch.setattr(review_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(chat_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(chat_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(chat_routes, "messages_collection", db["messages"])
    monkeypatch.setattr(chat_routes, "users_collection", db["users"])
    monkeypatch.setattr(notification_routes, "notifications_collection", db["notifications"])

    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    return db, cfg, TestClient(app)


def _seed_actors(db, cfg):
    svc = AccessTokenService(cfg.auth)
    actors = {}
    specs = (
        ("biz", "BUSINESS", None),
        ("other_client", "CLIENT", None),
        ("worker", "WORKER", None),
        ("applicant", "WORKER", None),
        ("other_worker", "WORKER", None),
        ("ver_admin", "ADMIN", "VERIFICATION_ADMIN"),
        ("support_admin", "ADMIN", "SUPPORT_ADMIN"),
        ("super_admin", "ADMIN", "SUPER_ADMIN"),
    )
    for label, role, admin_role in specs:
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": label,
            "last_name": "Actor",
            "email": f"{label}@iws.lk",
            "phone": "0770001111",
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
        if admin_role:
            doc["admin_role"] = admin_role
        db["users"].insert_one(doc)
        actors[label] = {
            "id": str(uid),
            "headers": {"Authorization": f"Bearer {svc.create_access_token(str(uid), doc['email'], role)}"},
        }
    return actors


def test_application_routes_and_service_business_parity(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    task_id = ObjectId()
    task_reject_id = ObjectId()
    for tid in (task_id, task_reject_id):
        db["tasks"].insert_one(
            {
                "_id": tid,
                "client_id": actors["biz"]["id"],
                "title": "Commercial Wiring",
                "category": "Electrical",
                "budget": 30000,
                "status": "OPEN",
                "application_count": 0,
            }
        )

    # Worker applies; non-workers blocked from applying or reading /applications/my-applications
    applied = client.post(
        "/applications/",
        headers=actors["worker"]["headers"],
        json={"task_id": str(task_id), "proposal_message": "Available today", "proposed_price": 28000},
    )
    assert applied.status_code == 200
    app_id = applied.json()["application"]["id"]

    applied_2 = client.post(
        "/api/v1/applications/",
        headers=actors["applicant"]["headers"],
        json={"task_id": str(task_reject_id), "proposal_message": "Ready", "proposed_price": 29000},
    )
    assert applied_2.status_code == 200
    app_2_id = applied_2.json()["application"]["id"]

    for non_worker in ("biz", "other_client", "ver_admin", "support_admin"):
        assert (
            client.post(
                "/applications/",
                headers=actors[non_worker]["headers"],
                json={"task_id": str(task_id), "proposal_message": "Blocked", "proposed_price": 1000},
            ).status_code
            == 403
        )
        assert client.get("/applications/my-applications", headers=actors[non_worker]["headers"]).status_code == 403

    assert client.get("/applications/my-applications", headers=actors["worker"]["headers"]).status_code == 200

    # Cross-client / worker / non-permitted admins cannot accept or reject
    for attacker in ("other_client", "worker", "ver_admin", "support_admin"):
        assert client.put(f"/applications/{app_id}/accept", headers=actors[attacker]["headers"]).status_code == 403
        assert client.put(f"/applications/{app_2_id}/reject", headers=actors[attacker]["headers"]).status_code == 403

    # BUSINESS owner accepts & rejects cleanly
    assert client.put(f"/applications/{app_id}/accept", headers=actors["biz"]["headers"]).status_code == 200
    assert client.put(f"/api/v1/applications/{app_2_id}/reject", headers=actors["biz"]["headers"]).status_code == 200

    # TaskApplicationService BUSINESS parity & policy enforcement
    class _MemTasks:
        def __init__(self):
            self.rows = {}

        def create(self, doc):
            row = {**doc, "id": "t-1"}
            self.rows["t-1"] = row
            return row

        def get_by_id(self, tid):
            return self.rows.get(tid)

        def list_available(self, **kwargs):
            return None

        def conditional_status_update(self, tid, expected_status, new_status, extra_fields=None):
            row = self.rows.get(tid)
            if not row or row["status"] != expected_status:
                return None
            row["status"] = new_status
            if extra_fields:
                row.update(extra_fields)
            return row

    class _MemApps:
        def create(self, doc):
            return {**doc, "id": "a-1"}

    service = TaskApplicationService(_MemTasks(), _MemApps())
    biz_actor = ActorContext(user_id="biz-1", role="BUSINESS")
    worker_actor = ActorContext(user_id="worker-1", role="WORKER")
    created_svc_task = service.create_task(
        biz_actor,
        CreateTaskCommand(title="Network setup", description="Cat6 cabling", category="IT", district="Colombo"),
    )
    assert created_svc_task["client_id"] == "biz-1"
    with pytest.raises(AuthorizationError):
        service.create_task(
            worker_actor,
            CreateTaskCommand(title="Forbidden", description="Worker cannot", category="IT", district="Colombo"),
        )
    with pytest.raises(AuthorizationError):
        service.submit_application(
            biz_actor,
            SubmitApplicationCommand(task_id="t-1", proposed_price_lkr=15000, message="Not a worker"),
        )
    svc_app = service.submit_application(
        worker_actor,
        SubmitApplicationCommand(task_id="t-1", proposed_price_lkr=15000, message="Ready"),
    )
    assert svc_app["worker_id"] == "worker-1"
    assert service.transition_task_status(biz_actor, "t-1", TaskStatus.CANCELLED)["status"] == "CANCELLED"


def test_review_routes_eligible_participants_and_anti_self_review(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Done repair",
            "status": "COMPLETED",
        }
    )

    # Non-participants & non-permitted roles are blocked from submitting reviews
    for attacker in ("other_client", "other_worker", "ver_admin", "support_admin", "super_admin"):
        res = client.post(
            "/reviews/",
            headers=actors[attacker]["headers"],
            json={"task_id": str(task_id), "reviewee_id": actors["worker"]["id"], "rating": 5, "comment": "Hi"},
        )
        assert res.status_code == 403

    # Self-review fails with 400
    assert (
        client.post(
            "/reviews/",
            headers=actors["biz"]["headers"],
            json={"task_id": str(task_id), "reviewee_id": actors["biz"]["id"], "rating": 5, "comment": "Self"},
        ).status_code
        == 400
    )

    # Client reviews worker and worker reviews client
    assert (
        client.post(
            "/reviews/",
            headers=actors["biz"]["headers"],
            json={"task_id": str(task_id), "reviewee_id": actors["worker"]["id"], "rating": 5, "comment": "Great"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/reviews/",
            headers=actors["worker"]["headers"],
            json={"task_id": str(task_id), "reviewee_id": actors["biz"]["id"], "rating": 5, "comment": "Prompt"},
        ).status_code
        == 200
    )

    # Review listing requires auth
    assert client.get(f"/reviews/task/{task_id}").status_code == 401
    assert client.get(f"/reviews/task/{task_id}", headers=actors["ver_admin"]["headers"]).status_code == 200


def test_chat_and_notification_participant_ownership_guards(monkeypatch) -> None:
    db, cfg, client = _build_env(monkeypatch)
    actors = _seed_actors(db, cfg)

    task_id = ObjectId()
    db["tasks"].insert_one(
        {
            "_id": task_id,
            "client_id": actors["biz"]["id"],
            "assigned_worker_id": actors["worker"]["id"],
            "title": "Plumbing job",
            "status": "ASSIGNED",
        }
    )
    db["applications"].insert_one(
        {
            "_id": ObjectId(),
            "task_id": str(task_id),
            "client_id": actors["biz"]["id"],
            "worker_id": actors["applicant"]["id"],
            "status": "APPLIED",
        }
    )

    # Outsiders cannot send or read messages
    for outsider in ("other_client", "other_worker", "ver_admin"):
        assert (
            client.post(
                "/chat/send",
                headers=actors[outsider]["headers"],
                json={"task_id": str(task_id), "receiver_id": actors["biz"]["id"], "text": "Sniffing"},
            ).status_code
            == 403
        )
        assert client.get(f"/chat/{task_id}", headers=actors[outsider]["headers"]).status_code == 403

    # Participant cannot message an outsider outside the task
    assert (
        client.post(
            "/chat/send",
            headers=actors["biz"]["headers"],
            json={"task_id": str(task_id), "receiver_id": actors["other_worker"]["id"], "text": "Wrong user"},
        ).status_code
        == 403
    )

    # BUSINESS, assigned worker & applicant can chat; SUPPORT_ADMIN can read dispute chat but not send
    assert (
        client.post(
            "/chat/send",
            headers=actors["biz"]["headers"],
            json={"task_id": str(task_id), "receiver_id": actors["worker"]["id"], "text": "See you at 9am"},
        ).status_code
        == 200
    )
    assert client.get(f"/chat/{task_id}", headers=actors["worker"]["headers"]).status_code == 200
    assert client.get(f"/api/v1/chat/{task_id}", headers=actors["applicant"]["headers"]).status_code == 200
    assert client.get(f"/chat/{task_id}", headers=actors["support_admin"]["headers"]).status_code == 200
    assert (
        client.post(
            "/chat/send",
            headers=actors["support_admin"]["headers"],
            json={"task_id": str(task_id), "receiver_id": actors["biz"]["id"], "text": "Blocked send"},
        ).status_code
        == 403
    )

    # Chatbot policy check
    monkeypatch.setattr(chat_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr("app.database.tasks_collection", db["tasks"])
    assert client.post("/chat/bot", headers=actors["biz"]["headers"], json={"message": "help"}).status_code == 200
    assert client.post("/chat/bot", headers=actors["ver_admin"]["headers"], json={"message": "help"}).status_code == 403

    # Strict SELF check on notifications (even super_admin cannot mutate another user's notification read flag)
    notif_id = ObjectId()
    db["notifications"].insert_one(
        {
            "_id": notif_id,
            "user_id": actors["biz"]["id"],
            "message": "Your task is assigned",
            "read": False,
        }
    )
    assert client.put(f"/notifications/{notif_id}/read", headers=actors["other_client"]["headers"]).status_code == 403
    assert client.put(f"/notifications/{notif_id}/read", headers=actors["super_admin"]["headers"]).status_code == 403
    assert client.put(f"/api/v1/notifications/{notif_id}/read", headers=actors["biz"]["headers"]).status_code == 200
    assert client.get("/notifications/unread-count", headers=actors["biz"]["headers"]).status_code == 200
    assert client.put("/notifications/read-all", headers=actors["biz"]["headers"]).status_code == 200
