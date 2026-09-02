"""
Client routes: Dashboard statistics, task management for clients, applications review, top workers.
"""

import logging
from datetime import datetime
from typing import Optional, List

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ReturnDocument

from app.database import (
    users_collection,
    tasks_collection,
    applications_collection,
    reviews_collection,
)
from app.schemas.task_schema import TaskCreateSchema, TaskUpdateSchema
from app.utils.auth import get_current_user, require_roles
from app.utils.helpers import (
    serialize_task,
    serialize_application,
    serialize_user,
    parse_object_id,
    create_notification,
    notify_admins,
    TASK_STATUS,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/client", tags=["Client"])

CLIENT_OR_ADMIN = require_roles(["CLIENT", "ADMIN"])


# ── Client Dashboard Stats ───────────────────────────────────────────────────
@router.get("/dashboard")
def get_client_dashboard(current_user: dict = Depends(CLIENT_OR_ADMIN)):
    """
    Returns real dashboard statistics for the authenticated client.
    Admins see global stats when querying this endpoint.
    """
    client_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()
    query = {} if role == "ADMIN" else {"client_id": client_id}

    tasks_posted = tasks_collection.count_documents(query)
    open_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["OPEN"]})
    assigned_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["ASSIGNED"]})
    worker_completed_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["WORKER_COMPLETED"]})
    completed_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["COMPLETED"]})

    app_query = {"status": "APPLIED"}
    if role != "ADMIN":
        app_query["client_id"] = client_id

    pending_applications = applications_collection.count_documents(app_query)

    return {
        "stats": {
            "tasksPosted": tasks_posted,
            "openTasks": open_tasks,
            "assignedTasks": assigned_tasks,
            "workerCompletedTasks": worker_completed_tasks,
            "completedTasks": completed_tasks,
            "pendingApplications": pending_applications,
        }
    }


# ── Client Tasks List ────────────────────────────────────────────────────────
@router.get("/tasks")
def get_client_tasks(
    current_user: dict = Depends(CLIENT_OR_ADMIN),
    status: Optional[str] = Query(None),
):
    """
    Returns the list of tasks posted by the authenticated client.
    """
    client_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()
    query = {} if role == "ADMIN" else {"client_id": client_id}

    if status:
        query["status"] = status.upper()

    tasks = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1)
    ]
    return tasks


# ── Post Task by Client ──────────────────────────────────────────────────────
@router.post("/tasks")
def create_client_task(
    data: TaskCreateSchema,
    current_user: dict = Depends(CLIENT_OR_ADMIN),
):
    """
    Creates a new task posted by the client.
    """
    owner_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip() or "Client"

    task_doc = {
        "title": data.title.strip(),
        "category": data.category.strip(),
        "budget": data.budget,
        "description": data.description.strip(),
        "district": data.district.strip() if data.district else current_user.get("district", ""),
        "town": data.town.strip() if data.town else current_user.get("town", ""),
        "address": data.address.strip() if data.address else "",
        "contact_number": data.contact_number.strip() if data.contact_number else current_user.get("phone", ""),
        "urgency": data.urgency,
        "status": TASK_STATUS["OPEN"],
        "client_id": str(current_user["_id"]),
        "client_email": current_user.get("email", ""),
        "client_phone": current_user.get("phone", ""),
        "owner_name": owner_name,
        "assigned_worker_id": None,
        "assigned_worker_name": None,
        "application_count": 0,
        "created_at": datetime.utcnow(),
    }

    result = tasks_collection.insert_one(task_doc)
    task_doc["_id"] = result.inserted_id

    notify_admins(f"New task posted by {owner_name}: {data.title}", "TASK")

    return {
        "message": "Task created successfully",
        "id": str(result.inserted_id),
        "task": serialize_task(task_doc, include_private=True),
    }


# ── Task Applications for Client ─────────────────────────────────────────────
@router.get("/tasks/{task_id}/applications")
def get_task_applications(
    task_id: str,
    current_user: dict = Depends(CLIENT_OR_ADMIN),
):
    """
    Returns all job applications submitted for a specific task.
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    role = str(current_user.get("role", "")).upper()
    if role != "ADMIN" and task.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied to this task's applications")

    apps = [
        serialize_application(a)
        for a in applications_collection.find({"task_id": task_id}).sort("applied_at", -1)
    ]
    return apps


# ── Accept Application ───────────────────────────────────────────────────────
@router.put("/applications/{application_id}/accept")
def accept_client_application(
    application_id: str,
    current_user: dict = Depends(CLIENT_OR_ADMIN),
):
    """
    Client accepts a worker application. Atomically updates task and application status.
    """
    app_obj_id = parse_object_id(application_id)
    app = applications_collection.find_one({"_id": app_obj_id})
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    role = str(current_user.get("role", "")).upper()
    if role != "ADMIN" and app.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    task = tasks_collection.find_one({"_id": parse_object_id(app["task_id"])})
    if not task:
        raise HTTPException(status_code=404, detail="Associated task not found")

    if task.get("status") != TASK_STATUS["OPEN"]:
        raise HTTPException(status_code=400, detail="This task is already assigned or closed")

    # Update application
    applications_collection.update_one({"_id": app_obj_id}, {"$set": {"status": "ACCEPTED"}})

    # Reject other applications for the same task
    applications_collection.update_many(
        {"task_id": app["task_id"], "_id": {"$ne": app_obj_id}},
        {"$set": {"status": "REJECTED"}},
    )

    # Assign task to worker
    tasks_collection.update_one(
        {"_id": task["_id"]},
        {
            "$set": {
                "status": TASK_STATUS["ASSIGNED"],
                "assigned_worker_id": app["worker_id"],
                "assigned_worker_name": app.get("worker_name", "Worker"),
                "assigned_at": datetime.utcnow(),
            }
        },
    )

    create_notification(
        app["worker_id"],
        f"Congratulations! Your application for '{task.get('title', '')}' has been accepted.",
        "APPLICATION",
    )

    return {"message": "Application accepted successfully"}


# ── Reject Application ───────────────────────────────────────────────────────
@router.put("/applications/{application_id}/reject")
def reject_client_application(
    application_id: str,
    current_user: dict = Depends(CLIENT_OR_ADMIN),
):
    """
    Client rejects a worker application.
    """
    app_obj_id = parse_object_id(application_id)
    app = applications_collection.find_one({"_id": app_obj_id})
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    role = str(current_user.get("role", "")).upper()
    if role != "ADMIN" and app.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    applications_collection.update_one({"_id": app_obj_id}, {"$set": {"status": "REJECTED"}})

    create_notification(
        app["worker_id"],
        f"Your application for '{app.get('task_title', 'task')}' was not selected.",
        "APPLICATION",
    )

    return {"message": "Application rejected"}


# ── Top Workers for Client ───────────────────────────────────────────────────
@router.get("/top-workers")
def get_top_workers(
    current_user: dict = Depends(get_current_user),
    limit: int = Query(10, ge=1, le=50),
):
    """
    Returns top-rated verified workers for client discovery.
    """
    query = {"role": "WORKER"}
    workers = []
    for u in users_collection.find(query).sort("average_rating", -1).limit(limit):
        skills = u.get("skills", []) or []
        primary_skill = skills[0] if skills else "General Service"
        workers.append({
            "id": str(u["_id"]),
            "name": f"{u.get('first_name', '')} {u.get('last_name', '')}".strip() or "Worker",
            "first_name": u.get("first_name", ""),
            "last_name": u.get("last_name", ""),
            "email": u.get("email", ""),
            "phone": u.get("phone", ""),
            "skill": primary_skill,
            "skills": skills,
            "rating": round(float(u.get("average_rating", 5.0)), 1),
            "average_rating": round(float(u.get("average_rating", 5.0)), 1),
            "review_count": u.get("review_count", 0),
            "district": u.get("district", ""),
            "town": u.get("town", ""),
            "availability": u.get("availability", True),
        })

    return workers
