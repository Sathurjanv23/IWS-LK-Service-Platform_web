"""Integration tests for MongoDB repository adapters using mongomock."""

import mongomock
import pytest
from pymongo import ASCENDING

from app.infrastructure.database.repositories import (
    MongoApplicationRepository,
    MongoReviewRepository,
    MongoTaskRepository,
    MongoUserRepository,
)
from app.shared.errors import DuplicateResourceError
from app.shared.pagination import PageRequest


def test_user_and_task_repositories_crud_pagination_and_atomic_update():
    db = mongomock.MongoClient().db
    db["users"].create_index([("email", ASCENDING)], unique=True)
    db["applications"].create_index([("task_id", ASCENDING), ("worker_id", ASCENDING)], unique=True)
    db["reviews"].create_index([("task_id", ASCENDING), ("reviewer_id", ASCENDING)], unique=True)

    uid = db["users"].insert_one({
        "email": "client@iws.lk",
        "first_name": "Client",
        "last_name": "One",
        "role": "CLIENT",
        "status": "Active",
    }).inserted_id

    user_repo = MongoUserRepository(db)
    assert user_repo.get_by_id("invalid-oid") is None
    assert user_repo.get_by_email("CLIENT@IWS.LK")["first_name"] == "Client"
    updated_user = user_repo.update_profile(str(uid), {"first_name": "Updated", "role": "ADMIN"})
    assert updated_user["first_name"] == "Updated"
    assert updated_user["role"] == "CLIENT"  # role protected from mass assignment

    task_repo = MongoTaskRepository(db)
    t1 = task_repo.create({
        "title": "Fix leaking pipe",
        "description": "Bathroom sink",
        "category": "Plumbing",
        "district": "Colombo",
        "urgency": "HIGH",
        "status": "OPEN",
        "client_id": str(uid),
    })
    page = task_repo.list_available(category="Plumbing", search="leaking", page=PageRequest(page=1, page_size=10))
    assert page.total == 1
    assert page.items[0]["id"] == t1["id"]

    # Conditional atomic status transition
    assigned = task_repo.conditional_status_update(
        t1["id"], expected_status="OPEN", new_status="ASSIGNED", extra_fields={"assigned_worker_id": "w1"}
    )
    assert assigned is not None and assigned["status"] == "ASSIGNED"
    # Second attempt from OPEN fails atomically
    assert task_repo.conditional_status_update(t1["id"], expected_status="OPEN", new_status="ASSIGNED") is None

    app_repo = MongoApplicationRepository(db)
    app_repo.create({"task_id": t1["id"], "worker_id": "w1", "client_id": str(uid), "status": "PENDING"})
    with pytest.raises(DuplicateResourceError):
        app_repo.create({"task_id": t1["id"], "worker_id": "w1", "client_id": str(uid), "status": "PENDING"})

    rev_repo = MongoReviewRepository(db)
    rev_repo.create({"task_id": t1["id"], "reviewer_id": str(uid), "reviewee_id": "w1", "rating": 5})
    assert len(rev_repo.list_for_reviewee("w1")) == 1
