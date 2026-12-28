"""
Shared helper utilities used across multiple route modules.
"""

import logging
import smtplib
import ssl
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

from app.config import settings
from app.database import notifications_collection, users_collection

logger = logging.getLogger(__name__)

# ── Sri Lankan districts ──────────────────────────────────────────────────────
SRI_LANKA_DISTRICTS = [
    "Ampara", "Anuradhapura", "Badulla", "Batticaloa", "Colombo",
    "Galle", "Gampaha", "Hambantota", "Jaffna", "Kalutara",
    "Kandy", "Kegalle", "Kilinochchi", "Kurunegala", "Mannar",
    "Matale", "Matara", "Monaragala", "Mullaitivu", "Nuwara Eliya",
    "Polonnaruwa", "Puttalam", "Ratnapura", "Trincomalee", "Vavuniya",
]

# ── Task status constants (Separated from Application States) ───────────────────
TASK_STATUS = {
    "DRAFT": "DRAFT",
    "OPEN": "OPEN",
    "ASSIGNED": "ASSIGNED",
    "IN_PROGRESS": "IN_PROGRESS",
    "AWAITING_CONFIRMATION": "AWAITING_CONFIRMATION",
    "WORKER_COMPLETED": "WORKER_COMPLETED",  # Backwards compatibility alias
    "COMPLETED": "COMPLETED",
    "CANCELLED": "CANCELLED",
    "DISPUTED": "DISPUTED",
}

# ── Application status constants ──────────────────────────────────────────────
APPLICATION_STATUS = {
    "APPLIED": "APPLIED",
    "ACCEPTED": "ACCEPTED",
    "REJECTED": "REJECTED",
    "WITHDRAWN": "WITHDRAWN",
}

# ── Service categories ────────────────────────────────────────────────────────
SERVICE_CATEGORIES = [
    "Plumbing", "Electrical", "Carpentry", "Painting", "Cleaning",
    "Gardening", "Moving", "IT Support", "Tutoring", "Cooking",
    "Driving", "Photography", "Event Management", "Security",
    "Beauty & Wellness", "AC Repair", "Appliance Repair",
    "Masonry", "Roofing", "General Labour", "Other",
]


# ── Time helper ───────────────────────────────────────────────────────────────
def now_iso() -> str:
    return datetime.utcnow().isoformat()


# ── ObjectId helper ───────────────────────────────────────────────────────────
def parse_object_id(id_value: str) -> ObjectId:
    try:
        return ObjectId(id_value)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid ID format")


# ── Serializers ───────────────────────────────────────────────────────────────
def serialize_user(user: dict, include_private: bool = False) -> dict:
    data = {
        "id": str(user["_id"]),
        "first_name": user.get("first_name", ""),
        "last_name": user.get("last_name", ""),
        "name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
        "email": user.get("email", ""),
        "role": user.get("role", ""),
        "phone": user.get("phone", ""),
        "district": user.get("district", ""),
        "town": user.get("town", ""),
        "status": user.get("status", "Pending"),
        "email_verified": user.get("email_verified", False),
        "created_at": str(user.get("created_at", "")),
        # Worker-specific fields
        "skills": user.get("skills", []),
        "bio": user.get("bio", ""),
        "experience": user.get("experience", ""),
        "preferred_categories": user.get("preferred_categories", []),
        "availability": user.get("availability", True),
        # Ratings (computed from reviews)
        "average_rating": user.get("average_rating", 0.0),
        "review_count": user.get("review_count", 0),
    }
    if include_private:
        data["otp_verified"] = user.get("email_verified", False)
    return data


def serialize_task(task: dict, include_private: bool = False) -> dict:
    data = {
        "id": str(task["_id"]),
        "title": task.get("title", ""),
        "category": task.get("category", ""),
        "budget": task.get("budget", 0),
        "description": task.get("description", ""),
        "district": task.get("district", ""),
        "town": task.get("town", ""),
        "location": f"{task.get('town', '')}, {task.get('district', '')}".strip(", ") or task.get("district", ""),
        "address": task.get("address", ""),
        "urgency": task.get("urgency", "MEDIUM"),
        "status": task.get("status", "OPEN"),
        "organizationId": task.get("organization_id"),
        "visibility": task.get("visibility", "marketplace_public"),
        "ownerName": task.get("owner_name", "Client"),
        "clientId": task.get("client_id", ""),
        "assignedWorkerId": task.get("assigned_worker_id"),
        "assignedWorkerName": task.get("assigned_worker_name"),
        "createdAt": str(task.get("created_at", "")),
        "completedAt": str(task.get("completed_at", "")) if task.get("completed_at") else None,
        "applicationCount": task.get("application_count", 0),
    }
    if include_private:
        data.update({
            "clientEmail": task.get("client_email", ""),
            "clientPhone": task.get("client_phone", ""),
            "contactNumber": task.get("contact_number", ""),
        })
    return data


def serialize_application(app: dict) -> dict:
    return {
        "id": str(app["_id"]),
        "taskId": app.get("task_id", ""),
        "taskTitle": app.get("task_title", ""),
        "taskCategory": app.get("task_category", ""),
        "taskBudget": app.get("task_budget", 0),
        "workerId": app.get("worker_id", ""),
        "workerName": app.get("worker_name", ""),
        "workerEmail": app.get("worker_email", ""),
        "workerPhone": app.get("worker_phone", ""),
        "clientId": app.get("client_id", ""),
        "organizationId": app.get("organization_id"),
        "proposalMessage": app.get("proposal_message", ""),
        "proposedPrice": app.get("proposed_price"),
        "status": app.get("status", "APPLIED"),
        "appliedAt": str(app.get("applied_at", "")),
    }


def serialize_review(review: dict) -> dict:
    return {
        "id": str(review["_id"]),
        "taskId": review.get("task_id", ""),
        "reviewerId": review.get("reviewer_id", ""),
        "reviewerName": review.get("reviewer_name", ""),
        "revieweeId": review.get("reviewee_id", ""),
        "rating": review.get("rating", 0),
        "comment": review.get("comment", ""),
        "createdAt": str(review.get("created_at", "")),
    }


def serialize_message(msg: dict) -> dict:
    return {
        "id": str(msg["_id"]),
        "taskId": msg.get("task_id", ""),
        "senderId": msg.get("sender_id", ""),
        "senderName": msg.get("sender_name", ""),
        "receiverId": msg.get("receiver_id", ""),
        "text": msg.get("text", ""),
        "createdAt": str(msg.get("created_at", "")),
    }


# ── Email helper ──────────────────────────────────────────────────────────────
def _mask_email_for_log(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def send_email(
    to_email: str,
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    raise_on_error: bool = True,
) -> bool:
    """
    Send an email via SMTP.
    Supports plain text and optional HTML multipart.
    If raise_on_error=False, logs the error and returns False instead of raising.
    """
    if not settings.MAIL_USERNAME or not settings.MAIL_PASSWORD or not settings.MAIL_FROM:
        msg = "Email not configured — SMTP/MAIL credentials must be set in .env."
        logger.warning("Email send aborted: %s", msg)
        if raise_on_error:
            raise HTTPException(status_code=503, detail="Email service unavailable")
        return False

    to_clean = to_email.strip()
    logger.info("Sending email to %s (Subject: '%s')", _mask_email_for_log(to_clean), subject)

    msg_obj = MIMEMultipart("alternative")
    msg_obj["Subject"] = subject
    if settings.SMTP_FROM_NAME:
        msg_obj["From"] = f"{settings.SMTP_FROM_NAME} <{settings.MAIL_FROM}>"
    else:
        msg_obj["From"] = settings.MAIL_FROM
    msg_obj["To"] = to_clean

    # Plain text part
    msg_obj.attach(MIMEText(body, "plain", "utf-8"))

    # HTML part if provided
    if html_body:
        msg_obj.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        context = ssl.create_default_context()
        if settings.SMTP_USE_SSL or settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, context=context, timeout=15) as server:
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
                server.sendmail(settings.MAIL_FROM, [to_clean], msg_obj.as_string())
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
                server.ehlo()
                if settings.SMTP_USE_TLS:
                    server.starttls(context=context)
                    server.ehlo()
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
                server.sendmail(settings.MAIL_FROM, [to_clean], msg_obj.as_string())

        logger.info("Email delivered successfully to %s", _mask_email_for_log(to_clean))
        return True

    except smtplib.SMTPAuthenticationError as exc:
        logger.error("Failed to send OTP email: SMTP authentication failed. Check username and App Password.")
        if raise_on_error:
            raise HTTPException(status_code=500, detail="SMTP authentication failed. Please check email credentials.")
        return False
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        smtp_code = getattr(exc, "smtp_code", None)
        logger.error(
            "Failed to send OTP email: type=%s smtp_code=%s (%s)",
            type(exc).__name__,
            smtp_code if smtp_code is not None else "n/a",
            str(exc).split("\n")[0],
        )
        if raise_on_error:
            raise HTTPException(status_code=500, detail="Email sending failed — check SMTP configuration.")
        return False


# ── Notifications ─────────────────────────────────────────────────────────────
def create_notification(user_id: str, message: str, notif_type: str = "GENERAL"):
    """Insert a notification for a single user. Silently skips invalid user_id."""
    if not user_id:
        return
    try:
        notifications_collection.insert_one({
            "user_id": user_id,
            "message": message,
            "type": notif_type,
            "read": False,
            "created_at": now_iso(),
        })
    except Exception as exc:
        logger.error("Failed to create notification for user %s: %s", user_id, exc)


def notify_admins(message: str, notif_type: str = "ADMIN"):
    """Send a notification to all admin users."""
    admins = users_collection.find({"role": "ADMIN"})
    for admin in admins:
        create_notification(str(admin["_id"]), message, notif_type)


# ── Update worker rating ──────────────────────────────────────────────────────
def refresh_worker_rating(worker_id: str):
    """Recompute average_rating and review_count for a worker from reviews collection."""
    from app.database import reviews_collection as rc
    pipeline = [
        {"$match": {"reviewee_id": worker_id}},
        {
            "$group": {
                "_id": None,
                "avg": {"$avg": "$rating"},
                "count": {"$sum": 1},
            }
        },
    ]
    result = list(rc.aggregate(pipeline))
    if result:
        avg = round(result[0]["avg"], 2)
        count = result[0]["count"]
    else:
        avg = 0.0
        count = 0

    users_collection.update_one(
        {"_id": parse_object_id(worker_id)},
        {"$set": {"average_rating": avg, "review_count": count}},
    )
