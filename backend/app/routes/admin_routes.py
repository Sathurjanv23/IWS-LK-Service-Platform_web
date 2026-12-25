"""
Admin routes: dashboard stats, user management, task moderation, audit log.
All endpoints require ADMIN role.
"""

import logging
from datetime import datetime, timezone

from app.database import (
    applications_collection,
    audit_collection,
    reviews_collection,
    tasks_collection,
    users_collection,
)
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.infrastructure.security.audit_logger import record_auth_event
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.domain import AccountStatus
from app.modules.identity.session_domain import SessionRevocationReason
from app.modules.identity.session_service import SessionRevocationService
from app.utils.auth import require_roles
from app.utils.helpers import parse_object_id, serialize_application, serialize_task, serialize_user
from fastapi import APIRouter, Depends, HTTPException, Query, Request

logger = logging.getLogger(__name__)
from app.routes.authz_routes import admin_authz_router

router = APIRouter(prefix="/admin", tags=["Admin"])
router.include_router(admin_authz_router)

ADMIN_ONLY = require_roles(["ADMIN"])


def _audit(admin_id: str, action: str, target: str, detail: str = ""):
    audit_collection.insert_one({
        "admin_id": admin_id,
        "action": action,
        "target": target,
        "detail": detail,
        "created_at": datetime.now(timezone.utc),
    })


def _revoke_suspended_account_sessions(
    *,
    request: Request,
    target_user: dict,
    actor_user: dict,
    now: datetime,
) -> int:
    """Revoke every active refresh session and advance tokens_valid_after when suspending."""
    db = getattr(users_collection, "database", None)
    if db is None:
        return 0
    revoker = SessionRevocationService(MongoSessionRepository(db), MongoUserRepository(db))
    revoked_count = revoker.revoke_on_account_lock(
        user_id=str(target_user["_id"]),
        target_status=AccountStatus.SUSPENDED,
        now=now,
    )
    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.SESSION_REVOKED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=str(target_user["_id"]),
        actor_role=str(actor_user.get("role") or "ADMIN"),
        email=str(target_user.get("email") or ""),
        metadata={
            "reason": SessionRevocationReason.ACCOUNT_SUSPENDED.value,
            "revoked_count": revoked_count,
            "actor_id": str(actor_user["_id"]),
        },
        now=now,
    )
    return revoked_count


# ── Dashboard ─────────────────────────────────────────────────────────────────
@router.get("/dashboard")
def admin_dashboard(current_user: dict = Depends(ADMIN_ONLY)):
    return {
        "stats": {
            "totalUsers": users_collection.count_documents({}),
            "totalClients": users_collection.count_documents({"role": "CLIENT"}),
            "totalWorkers": users_collection.count_documents({"role": "WORKER"}),
            "totalAdmins": users_collection.count_documents({"role": "ADMIN"}),
            "activeUsers": users_collection.count_documents({"status": "Active"}),
            "pendingUsers": users_collection.count_documents({"status": "Pending"}),
            "suspendedUsers": users_collection.count_documents({"status": "Suspended"}),
            "totalTasks": tasks_collection.count_documents({}),
            "openTasks": tasks_collection.count_documents({"status": "OPEN"}),
            "assignedTasks": tasks_collection.count_documents({"status": "ASSIGNED"}),
            "workerCompletedTasks": tasks_collection.count_documents({"status": "WORKER_COMPLETED"}),
            "completedTasks": tasks_collection.count_documents({"status": "COMPLETED"}),
            "cancelledTasks": tasks_collection.count_documents({"status": "CANCELLED"}),
            "totalApplications": applications_collection.count_documents({}),
            "pendingApplications": applications_collection.count_documents({"status": "APPLIED"}),
            "totalReviews": reviews_collection.count_documents({}),
        }
    }


# ── Users ─────────────────────────────────────────────────────────────────────
@router.get("/users")
def get_all_users(
    current_user: dict = Depends(ADMIN_ONLY),
    search: str = Query(""),
    role: str = Query(""),
    status: str = Query(""),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    query: dict = {}
    if search:
        query["$or"] = [
            {"email": {"$regex": search, "$options": "i"}},
            {"first_name": {"$regex": search, "$options": "i"}},
            {"last_name": {"$regex": search, "$options": "i"}},
        ]
    if role:
        query["role"] = role.upper()
    if status:
        query["status"] = status

    skip = (page - 1) * limit
    total = users_collection.count_documents(query)
    users = [
        serialize_user(u)
        for u in users_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"users": users, "total": total, "page": page, "limit": limit}


@router.put("/users/{user_id}/suspend")
def suspend_user(user_id: str, request: Request, current_user: dict = Depends(ADMIN_ONLY)):
    user = users_collection.find_one({"_id": parse_object_id(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if str(user["_id"]) == str(current_user["_id"]):
        raise HTTPException(status_code=400, detail="Admins cannot suspend themselves")

    now = datetime.now(timezone.utc)
    users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": {"status": "Suspended", "updated_at": now}},
    )
    revoked_count = _revoke_suspended_account_sessions(
        request=request,
        target_user=user,
        actor_user=current_user,
        now=now,
    )
    _audit(str(current_user["_id"]), "SUSPEND_USER", user_id, f"Suspended {user.get('email')}")
    return {"message": "User suspended", "revoked_sessions": revoked_count}


@router.put("/users/{user_id}/activate")
def activate_user(user_id: str, current_user: dict = Depends(ADMIN_ONLY)):
    user = users_collection.find_one({"_id": parse_object_id(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    users_collection.update_one({"_id": user["_id"]}, {"$set": {"status": "Active"}})
    _audit(str(current_user["_id"]), "ACTIVATE_USER", user_id, f"Activated {user.get('email')}")
    return {"message": "User activated"}


# ── Tasks ─────────────────────────────────────────────────────────────────────
@router.get("/tasks")
def get_all_tasks(
    current_user: dict = Depends(ADMIN_ONLY),
    status: str = Query(""),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    query: dict = {}
    if status:
        query["status"] = status.upper()

    skip = (page - 1) * limit
    total = tasks_collection.count_documents(query)
    tasks = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"tasks": tasks, "total": total, "page": page, "limit": limit}


@router.put("/tasks/{task_id}/cancel")
def admin_cancel_task(task_id: str, current_user: dict = Depends(ADMIN_ONLY)):
    from app.utils.helpers import TASK_STATUS
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$set": {"status": TASK_STATUS["CANCELLED"], "cancelled_by_admin": True, "cancelled_at": datetime.utcnow()}},
    )
    _audit(str(current_user["_id"]), "CANCEL_TASK", task_id, f"Cancelled task: {task.get('title')}")
    return {"message": "Task cancelled by admin"}


# ── Applications ──────────────────────────────────────────────────────────────
@router.get("/applications")
def get_all_applications(
    current_user: dict = Depends(ADMIN_ONLY),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    skip = (page - 1) * limit
    total = applications_collection.count_documents({})
    apps = [
        serialize_application(a)
        for a in applications_collection.find({}).sort("applied_at", -1).skip(skip).limit(limit)
    ]
    return {"applications": apps, "total": total, "page": page, "limit": limit}


# ── Reviews ───────────────────────────────────────────────────────────────────
@router.get("/reviews")
def get_all_reviews(
    current_user: dict = Depends(ADMIN_ONLY),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    from app.utils.helpers import serialize_review
    skip = (page - 1) * limit
    total = reviews_collection.count_documents({})
    reviews = [
        serialize_review(r)
        for r in reviews_collection.find({}).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"reviews": reviews, "total": total, "page": page, "limit": limit}


# ── Audit Log ─────────────────────────────────────────────────────────────────
@router.get("/audit-log")
def get_audit_log(
    current_user: dict = Depends(ADMIN_ONLY),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    skip = (page - 1) * limit
    total = audit_collection.count_documents({})
    logs = [
        {
            "id": str(entry["_id"]),
            "adminId": entry.get("admin_id"),
            "action": entry.get("action"),
            "target": entry.get("target"),
            "detail": entry.get("detail"),
            "createdAt": str(entry.get("created_at", "")),
        }
        for entry in audit_collection.find({}).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"logs": logs, "total": total, "page": page, "limit": limit}


@router.get("/security-events")
def get_security_events(
    current_user: dict = Depends(ADMIN_ONLY),
    event_type: str = Query(""),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Return privacy-redacted structured authentication security events for administrators."""
    from app.database import db_manager

    active_db = getattr(users_collection, "database", None) or db_manager.get_database()
    audit_col = active_db["auth_audit_logs"]
    query: dict = {}
    if event_type.strip():
        query["event_type"] = event_type.strip().lower()

    skip = (page - 1) * limit
    total = audit_col.count_documents(query)
    events = [
        {
            "event_id": str(ev.get("event_id") or ev.get("_id")),
            "user_id": ev.get("user_id"),
            "event_type": ev.get("event_type"),
            "outcome": ev.get("outcome"),
            "actor_role": ev.get("actor_role") or "",
            "device_label": ev.get("device_label") or "Unknown Device",
            "ip_prefix": ev.get("ip_prefix") or "unknown",
            "target_email_masked": ev.get("target_email_masked"),
            "created_at": str(ev.get("created_at", "")),
        }
        for ev in audit_col.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"events": events, "total": total, "page": page, "limit": limit}


# ── Top Workers ───────────────────────────────────────────────────────────────
@router.get("/top-workers")
def get_top_workers(
    current_user: dict = Depends(ADMIN_ONLY),
    limit: int = Query(10, ge=1, le=50),
):
    workers = [
        serialize_user(w)
        for w in users_collection.find({"role": "WORKER", "status": "Active"})
        .sort([("average_rating", -1), ("review_count", -1)])
        .limit(limit)
    ]
    return workers


# ── Admin Management (Super Admin only) ───────────────────────────────────────
@router.get("/admins")
def get_all_admins(current_user: dict = Depends(ADMIN_ONLY)):
    """
    Returns list of all administrators with roles and status.
    """
    admins = [
        {
            "id": str(a["_id"]),
            "first_name": a.get("first_name", ""),
            "last_name": a.get("last_name", ""),
            "name": a.get("name") or f"{a.get('first_name', '')} {a.get('last_name', '')}".strip() or "Admin",
            "email": a.get("email", ""),
            "role": a.get("role", "ADMIN"),
            "admin_role": a.get("admin_role") or "ADMIN",
            "status": a.get("status", "Active"),
            "email_verified": a.get("email_verified", True),
            "last_login_at": str(a.get("last_login_at", "")) if a.get("last_login_at") else None,
            "created_at": str(a.get("created_at", "")),
        }
        for a in users_collection.find({"role": "ADMIN"}).sort("created_at", -1)
    ]
    return {"admins": admins, "total": len(admins)}


@router.post("/invite")
def invite_admin(
    payload: dict,
    current_user: dict = Depends(ADMIN_ONLY),
):
    """
    Super Admin invites another administrator via single-use email invitation token.
    """
    from app.config import settings
    from app.database import db_manager
    from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
    from app.modules.identity.token_domain import AuthTokenPurpose
    from app.modules.identity.token_service import AuthTokenService
    from app.utils.helpers import send_email

    email = str(payload.get("email", "")).strip().lower()
    first_name = str(payload.get("first_name", "")).strip() or "Admin"
    last_name = str(payload.get("last_name", "")).strip()
    admin_role = str(payload.get("admin_role", "ADMIN")).strip().upper()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    existing = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})
    if existing:
        raise HTTPException(status_code=400, detail="A user with this email address already exists.")

    # Create pending admin user
    new_admin = {
        "email": email,
        "normalized_email": email,
        "first_name": first_name,
        "last_name": last_name,
        "name": f"{first_name} {last_name}".strip(),
        "role": "ADMIN",
        "admin_role": admin_role,
        "status": "Pending_Invite",
        "email_verified": False,
        "created_by": str(current_user["_id"]),
        "created_at": datetime.utcnow(),
    }
    insert_res = users_collection.insert_one(new_admin)

    # Issue single-use hashed invitation token in auth_tokens (no plaintext persisted)
    active_db = getattr(users_collection, "database", None) or db_manager.get_database()
    token_svc = AuthTokenService(MongoAuthTokenRepository(active_db), pepper=settings.OTP_PEPPER)
    issued = token_svc.issue_secret_token(
        purpose=AuthTokenPurpose.ADMIN_INVITE,
        destination=email,
        user_id=str(insert_res.inserted_id),
        ttl_minutes=48 * 60,
        metadata={"admin_role": admin_role},
    )
    token = issued.plaintext_value

    invite_link = f"{settings.FRONTEND_URL}/admin/accept-invite?token={token}"

    send_email(
        email,
        "IWS.LK — Administrative Access Invitation",
        (
            f"Hello {first_name},\n\n"
            f"You have been invited to join IWS.LK as a {admin_role}.\n\n"
            f"Click the link below to set your password and activate your admin account:\n\n"
            f"  {invite_link}\n\n"
            f"This link expires in 48 hours and can only be used once.\n\n"
            f"IWS.LK Security Team"
        ),
        raise_on_error=False,
    )

    _audit(
        str(current_user["_id"]),
        "INVITE_ADMIN",
        email,
        f"Invited {email} as {admin_role}",
    )

    return {
        "message": f"Invitation sent to {email} ({admin_role})",
        "invite_link_dev": invite_link,
    }


@router.put("/admins/{admin_id}/role")
def update_admin_role(
    admin_id: str,
    payload: dict,
    current_user: dict = Depends(ADMIN_ONLY),
):
    """
    Super Admin updates another administrator's permission role.
    """
    new_role = str(payload.get("admin_role", "")).strip().upper()
    if new_role not in ("SUPER_ADMIN", "ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"):
        raise HTTPException(status_code=400, detail="Invalid admin role")

    admin = users_collection.find_one({"_id": parse_object_id(admin_id)})
    if not admin or admin.get("role") != "ADMIN":
        raise HTTPException(status_code=404, detail="Admin account not found")

    users_collection.update_one(
        {"_id": admin["_id"]},
        {"$set": {"admin_role": new_role, "updated_at": datetime.utcnow()}},
    )

    _audit(
        str(current_user["_id"]),
        "UPDATE_ADMIN_ROLE",
        admin_id,
        f"Changed role of {admin.get('email')} to {new_role}",
    )

    return {"message": f"Admin role updated to {new_role}"}


@router.put("/admins/{admin_id}/status")
def update_admin_status(
    admin_id: str,
    payload: dict,
    request: Request,
    current_user: dict = Depends(ADMIN_ONLY),
):
    """
    Super Admin activates or suspends an administrator.
    """
    new_status = str(payload.get("status", "")).strip()
    if new_status not in ("Active", "Suspended"):
        raise HTTPException(status_code=400, detail="Invalid status")

    admin = users_collection.find_one({"_id": parse_object_id(admin_id)})
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")

    if str(admin["_id"]) == str(current_user["_id"]):
        raise HTTPException(status_code=400, detail="Admins cannot change their own status")

    now = datetime.now(timezone.utc)
    users_collection.update_one(
        {"_id": admin["_id"]},
        {"$set": {"status": new_status, "updated_at": now}},
    )
    revoked_count = 0
    if new_status == "Suspended":
        revoked_count = _revoke_suspended_account_sessions(
            request=request,
            target_user=admin,
            actor_user=current_user,
            now=now,
        )

    _audit(
        str(current_user["_id"]),
        "UPDATE_ADMIN_STATUS",
        admin_id,
        f"Set status of {admin.get('email')} to {new_status}",
    )

    return {
        "message": f"Admin status updated to {new_status}",
        "revoked_sessions": revoked_count,
    }

