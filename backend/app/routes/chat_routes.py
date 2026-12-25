"""
Chat routes:
- POST /chat/send — send a message in a task conversation
- GET  /chat/{task_id} — fetch message history for a task
- POST /chat/bot — AI chatbot (Ollama + fallback)

Authorization: Only the task's client and assigned worker (or applicant) may chat.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authz_audit_logger,
    get_authorization_engine,
    get_policy_principal,
    require_permission,
)
from app.config import settings
from app.database import (
    applications_collection,
    messages_collection,
    tasks_collection,
    users_collection,
)
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.modules.authorization import (
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
    effective_roles_for_principal,
)
from app.modules.authorization.catalog import ROLE_CATALOG
from app.modules.authorization.engine import AuthorizationPolicyEngine
from app.schemas.chat_schema import ChatBotSchema, SendMessageSchema
from app.utils.auth import get_current_user
from app.utils.helpers import create_notification, parse_object_id, serialize_message

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


def _is_admin_principal(principal: PolicyPrincipal) -> bool:
    return any(
        ROLE_CATALOG[role].is_admin
        for role in effective_roles_for_principal(principal)
        if role in ROLE_CATALOG
    )


def _chat_participants(task: dict) -> frozenset[str]:
    task_id_str = str(task["_id"])
    participants = {
        uid
        for uid in (task.get("client_id"), task.get("assigned_worker_id"))
        if uid
    }
    for app_doc in applications_collection.find({"task_id": task_id_str}, {"worker_id": 1}):
        wid = app_doc.get("worker_id")
        if wid:
            participants.add(str(wid))
    return frozenset(participants)


# ── Send Message ──────────────────────────────────────────────────────────────
@router.post("/send")
def send_message(
    data: SendMessageSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.CHAT_CREATE, resource_type=ResourceType.CHAT)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(data.task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    is_admin = _is_admin_principal(principal)
    participant_ids = _chat_participants(task)
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.CHAT_CREATE,
        relationship=(
            RelationshipPredicate.ANY
            if is_admin
            else RelationshipPredicate.CHAT_PARTICIPANT
        ),
        facts=ResourceFacts(
            resource_type=ResourceType.CHAT,
            resource_id=str(task["_id"]),
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
            participant_ids=participant_ids,
        ),
        request=request,
    )

    # Validate receiver exists and is a participant
    receiver = users_collection.find_one({"_id": parse_object_id(data.receiver_id)})
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")

    receiver_id = str(receiver["_id"])
    sender_id = str(current_user["_id"])

    # Prevent messaging an arbitrary user — receiver must be a task participant
    if not is_admin and receiver_id not in participant_ids:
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
    request: Request,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.CHAT_READ, resource_type=ResourceType.CHAT)
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    is_admin = _is_admin_principal(principal)
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.CHAT_READ,
        relationship=(
            RelationshipPredicate.ANY
            if is_admin
            else RelationshipPredicate.CHAT_PARTICIPANT
        ),
        facts=ResourceFacts(
            resource_type=ResourceType.CHAT,
            resource_id=str(task["_id"]),
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
            participant_ids=_chat_participants(task),
        ),
        request=request,
    )

    user_id = str(current_user["_id"])

    query: dict = {"task_id": task_id}
    if not is_admin:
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
    _decision: PolicyDecision = Depends(
        require_permission(Permission.CHAT_CREATE, resource_type=ResourceType.CHAT)
    ),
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