from fastapi import APIRouter, HTTPException, Depends, Request
from bson import ObjectId
from datetime import datetime

from app.database import tasks_collection, applications_collection
from app.utils.auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post("/")
async def create_task(request: Request, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "CLIENT":
        raise HTTPException(status_code=403, detail="Only clients can post tasks")

    task = await request.json()

    title = str(task.get("title", "")).strip()
    description = str(task.get("description", "")).strip()
    category = str(task.get("category", "")).strip()
    budget = task.get("budget", 0)

    if not title:
        raise HTTPException(status_code=400, detail="Title is required")

    if not description:
        raise HTTPException(status_code=400, detail="Description is required")

    if not category:
        raise HTTPException(status_code=400, detail="Category is required")

    try:
        budget = float(budget)
    except Exception:
        raise HTTPException(status_code=400, detail="Budget must be a valid number")

    task_data = {
        "title": title,
        "description": description,
        "category": category,
        "budget": budget,
        "urgency": str(task.get("urgency", "MEDIUM")).strip(),
        "district": str(task.get("district", "")).strip(),
        "town": str(task.get("town", "")).strip(),
        "address": str(task.get("address", "")).strip(),
        "contact_number": str(task.get("contact_number", "")).strip(),

        "posted_by": current_user["email"],
        "client_email": current_user["email"],
        "client_name": (
            current_user.get("first_name", "") + " " + current_user.get("last_name", "")
        ).strip(),
        "client_phone": current_user.get("phone", ""),

        "status": "OPEN",
        "created_at": datetime.utcnow(),
    }

    result = tasks_collection.insert_one(task_data)

    return {
        "message": "Task created successfully",
        "task_id": str(result.inserted_id),
    }


@router.get("/")
def get_tasks(current_user: dict = Depends(get_current_user)):
    query = {}

    if current_user["role"] == "WORKER":
        query = {"status": "OPEN"}

    tasks = []

    for task in tasks_collection.find(query).sort("created_at", -1):
        task["_id"] = str(task["_id"])
        tasks.append(task)

    return tasks


@router.get("/my-tasks")
def get_my_tasks(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "CLIENT":
        raise HTTPException(status_code=403, detail="Only clients can view own tasks")

    tasks = []

    for task in tasks_collection.find({"posted_by": current_user["email"]}).sort("created_at", -1):
        task["_id"] = str(task["_id"])
        tasks.append(task)

    return tasks


@router.post("/{task_id}/apply")
def apply_task(task_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "WORKER":
        raise HTTPException(status_code=403, detail="Only workers can apply for tasks")

    if not ObjectId.is_valid(task_id):
        raise HTTPException(status_code=400, detail="Invalid task id")

    task = tasks_collection.find_one({"_id": ObjectId(task_id)})

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.get("status") != "OPEN":
        raise HTTPException(status_code=400, detail="This task is not open")

    existing_application = applications_collection.find_one({
        "task_id": task_id,
        "worker_email": current_user["email"],
    })

    if existing_application:
        raise HTTPException(status_code=400, detail="You already applied for this task")

    application_data = {
        "task_id": task_id,
        "task_title": task.get("title", ""),
        "category": task.get("category", ""),
        "budget": task.get("budget", ""),
        "district": task.get("district", ""),
        "town": task.get("town", ""),
        "address": task.get("address", ""),
        "contact_number": task.get("contact_number", ""),

        "client_email": task.get("client_email", ""),
        "client_name": task.get("client_name", ""),
        "client_phone": task.get("contact_number", ""),

        "worker_email": current_user["email"],
        "worker_name": (
            current_user.get("first_name", "") + " " + current_user.get("last_name", "")
        ).strip(),
        "worker_phone": current_user.get("phone", ""),

        "status": "PENDING",
        "applied_at": datetime.utcnow(),
    }

    applications_collection.insert_one(application_data)

    return {"message": "Applied successfully"}


@router.get("/my-applications")
def get_my_applications(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "WORKER":
        raise HTTPException(status_code=403, detail="Only workers can view applications")

    applications = []

    for app in applications_collection.find({"worker_email": current_user["email"]}).sort("applied_at", -1):
        app["_id"] = str(app["_id"])
        applications.append(app)

    return applications