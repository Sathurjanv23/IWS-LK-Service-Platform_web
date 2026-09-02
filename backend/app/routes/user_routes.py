"""
User profile routes: view and update profile, change password, assigned jobs for workers.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from app.database import users_collection, tasks_collection, applications_collection
from app.schemas.user_schema import UpdateProfileSchema, ChangePasswordSchema
from app.utils.auth import get_current_user, require_roles, hash_password, verify_password
from app.utils.helpers import serialize_user, serialize_task, serialize_application

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user", tags=["User Profile"])


@router.get("/profile")
def get_profile(current_user: dict = Depends(get_current_user)):
    return serialize_user(current_user)


@router.put("/profile")
def update_profile(
    data: UpdateProfileSchema,
    current_user: dict = Depends(get_current_user),
):
    update_data = {}
    for field, value in data.model_dump().items():
        if value is not None:
            if isinstance(value, str):
                update_data[field] = value.strip()
            else:
                update_data[field] = value

    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")

    users_collection.update_one({"_id": current_user["_id"]}, {"$set": update_data})
    updated = users_collection.find_one({"_id": current_user["_id"]})
    return {"message": "Profile updated successfully", "user": serialize_user(updated)}


@router.put("/change-password")
def change_password(
    data: ChangePasswordSchema,
    current_user: dict = Depends(get_current_user),
):
    if not verify_password(data.current_password, current_user.get("password", "")):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$set": {"password": hash_password(data.new_password), "updated_at": datetime.utcnow()}},
    )
    return {"message": "Password changed successfully"}


@router.get("/assigned-jobs")
def get_assigned_jobs(
    current_user: dict = Depends(require_roles(["WORKER", "ADMIN"])),
    page: int = 1,
    limit: int = 20,
):
    worker_id = str(current_user["_id"])
    query = {"assigned_worker_id": worker_id}
    skip = (page - 1) * limit
    total = tasks_collection.count_documents(query)
    jobs = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"jobs": jobs, "total": total, "page": page, "limit": limit}


@router.get("/dashboard/worker")
def worker_dashboard(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    worker_id = str(current_user["_id"])
    return {
        "stats": {
            "availableJobs": tasks_collection.count_documents({"status": "OPEN"}),
            "appliedJobs": applications_collection.count_documents({"worker_id": worker_id}),
            "assignedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id, "status": "ASSIGNED"
            }),
            "completedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id, "status": "COMPLETED"
            }),
            "averageRating": current_user.get("average_rating", 0.0),
            "reviewCount": current_user.get("review_count", 0),
        }
    }


@router.get("/dashboard/client")
def client_dashboard(current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))):
    client_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()
    query = {} if role == "ADMIN" else {"client_id": client_id}

    return {
        "stats": {
            "tasksPosted": tasks_collection.count_documents(query),
            "openTasks": tasks_collection.count_documents({**query, "status": "OPEN"}),
            "assignedTasks": tasks_collection.count_documents({**query, "status": "ASSIGNED"}),
            "workerCompletedTasks": tasks_collection.count_documents({**query, "status": "WORKER_COMPLETED"}),
            "completedTasks": tasks_collection.count_documents({**query, "status": "COMPLETED"}),
            "pendingApplications": applications_collection.count_documents(
                {"client_id": client_id, "status": "APPLIED"} if role != "ADMIN" else {"status": "APPLIED"}
            ),
        }
    }