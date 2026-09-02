"""
Chat routes:
- POST /chat/send — send a message in a task conversation
- GET  /chat/{task_id} — fetch message history for a task
- POST /chat/bot — AI chatbot (Ollama + fallback)

Authorization: Only the task's client and assigned worker (or applicant) may chat.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import messages_collection, tasks_collection, applications_collection, users_collection
from app.schemas.chat_schema import SendMessageSchema, ChatBotSchema
from app.utils.auth import get_current_user
from app.utils.helpers import serialize_message, parse_object_id, create_notification
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


def _check_chat_access(task: dict, current_user: dict) -> bool:
    """
    Returns True if the user is allowed to participate in this task's chat.
    Allowed: admin, task client, assigned worker, or any applicant.
    """
    user_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()

    if role == "ADMIN":
        return True
    if task.get("client_id") == user_id:
        return True
    if task.get("assigned_worker_id") == user_id:
        return True

    # Any applicant
    task_id = str(task["_id"])
    app = applications_collection.find_one({"task_id": task_id, "worker_id": user_id})
    return app is not None


# ── Send Message ──────────────────────────────────────────────────────────────
@router.post("/send")
def send_message(
    data: SendMessageSchema,
    current_user: dict = Depends(get_current_user),
):
    task = tasks_collection.find_one({"_id": parse_object_id(data.task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if not _check_chat_access(task, current_user):
        raise HTTPException(status_code=403, detail="You are not authorized to chat on this task")

    # Validate receiver exists and is a participant
    receiver = users_collection.find_one({"_id": parse_object_id(data.receiver_id)})
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")

    receiver_id = str(receiver["_id"])
    task_client_id = task.get("client_id", "")
    task_worker_id = task.get("assigned_worker_id", "")
    sender_id = str(current_user["_id"])

    # Prevent messaging an arbitrary user — receiver must be the other task participant
    role = str(current_user.get("role", "")).upper()
    if role != "ADMIN":
        valid_receiver = receiver_id in (task_client_id, task_worker_id) or (
            # Worker applicant chatting with client
            receiver_id == task_client_id
        )
        if not valid_receiver:
            # Check if receiver has an application on this task
            task_id_str = str(task["_id"])
            has_app = applications_collection.find_one(
                {"task_id": task_id_str, "worker_id": receiver_id}
            )
            if not has_app and receiver_id not in (task_client_id, task_worker_id):
                raise HTTPException(status_code=403, detail="Receiver is not a participant in this task")

    sender_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    msg_doc = {
        "task_id": str(task["_id"]),
        "sender_id": sender_id,
        "sender_name": sender_name,
        "receiver_id": receiver_id,
        "text": data.text,
        "created_at": datetime.utcnow(),
    }
    result = messages_collection.insert_one(msg_doc)
    msg_doc["_id"] = result.inserted_id

    create_notification(
        receiver_id,
        f"New message from {sender_name or 'User'}",
        "CHAT",
    )

    return {"message": "Message sent", "data": serialize_message(msg_doc)}


# ── Get Messages for Task ─────────────────────────────────────────────────────
@router.get("/{task_id}")
def get_messages(
    task_id: str,
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if not _check_chat_access(task, current_user):
        raise HTTPException(status_code=403, detail="You are not authorized to view this conversation")

    user_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()

    query: dict = {"task_id": task_id}
    if role != "ADMIN":
        query["$or"] = [{"sender_id": user_id}, {"receiver_id": user_id}]

    skip = (page - 1) * limit
    total = messages_collection.count_documents(query)
    messages = [
        serialize_message(m)
        for m in messages_collection.find(query).sort("created_at", 1).skip(skip).limit(limit)
    ]

    return {"messages": messages, "total": total, "page": page, "limit": limit}


# ── AI Chatbot ────────────────────────────────────────────────────────────────
def _get_fallback_reply(message: str, role: str) -> str:
    text = message.lower()
    if any(w in text for w in ["post task", "create task", "new task"]):
        return "To post a task, go to your Client Dashboard → Post Task, fill in the details and submit."
    if any(w in text for w in ["apply", "job", "work"]):
        return "To apply for a job, go to Available Tasks and click Apply on a task that matches your skills."
    if "dashboard" in text:
        return f"Your {role.lower()} dashboard shows your stats, tasks, and activity."
    if "profile" in text:
        return "You can update your profile from the Profile page — add your skills, bio, and availability."
    if any(w in text for w in ["review", "rating"]):
        return "After a task is completed, both client and worker can leave a 1–5 star review."
    if any(w in text for w in ["recommend", "suggestion"]):
        return "Workers can see their personalized job recommendations on the Recommended Jobs page."
    return (
        "I'm here to help! You can ask me about posting tasks, applying for jobs, "
        "dashboard features, your profile, reviews, or recommendations."
    )


@router.post("/bot")
def chat_with_bot(
    data: ChatBotSchema,
    current_user: dict = Depends(get_current_user),
):
    user_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()
    user_role = current_user.get("role", "USER")

    # Build context from open tasks
    from app.database import tasks_collection as tc
    tasks = list(tc.find({"status": "OPEN"}).sort("created_at", -1).limit(5))
    context = "\n".join(
        f"- {t.get('title')} ({t.get('category')}) — Rs.{t.get('budget')} in {t.get('district', 'N/A')}"
        for t in tasks
    ) or "No open tasks available right now."

    prompt = (
        f"You are the IWS.LK AI Assistant for a Sri Lankan service marketplace.\n"
        f"User: {user_name or 'User'} | Role: {user_role}\n\n"
        f"Current open jobs:\n{context}\n\n"
        f"User question: {data.message}\n\n"
        f"Reply helpfully and concisely. You may reply in English, Tamil, or Sinhala."
    )

    try:
        import requests as req
        response = req.post(
            settings.OLLAMA_URL,
            json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=settings.OLLAMA_TIMEOUT,
        )
        if response.ok:
            reply = response.json().get("response", "").strip()
            if reply:
                return {"reply": reply}
    except Exception as exc:
        logger.debug("Ollama unavailable: %s", exc)

    return {"reply": _get_fallback_reply(data.message, user_role)}