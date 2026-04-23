from fastapi import APIRouter, HTTPException, Depends
from app.schemas.task_schema import TaskSchema
from app.database import tasks_collection
from app.utils.auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post("/")
def create_task(task: TaskSchema, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "CLIENT":
        raise HTTPException(status_code=403, detail="Only clients can post tasks")

    task_data = task.dict()
    task_data["posted_by"] = current_user["email"]

    result = tasks_collection.insert_one(task_data)

    return {
        "message": "Task created successfully",
        "task_id": str(result.inserted_id)
    }


@router.get("/")
def get_tasks(current_user: dict = Depends(get_current_user)):
    tasks = []
    for task in tasks_collection.find():
        task["_id"] = str(task["_id"])
        tasks.append(task)
    return tasks