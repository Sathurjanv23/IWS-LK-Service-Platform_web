"""
Admin routes: dashboard stats, user management, task moderation, audit log.
All endpoints require ADMIN role.
"""

import logging
import uuid
from datetime import datetime, timezone

from app.api.standards import PaginationMeta
from app.bootstrap.authz_providers import (
    get_policy_principal,
    require_any_permission,
    require_permission,
)
from app.bootstrap.org_providers import get_org_db, resolve_collection_org_db
from app.bootstrap.providers import get_settings
from app.core.settings import EnterpriseSettings
from app.database import (
    applications_collection,
    audit_collection,
    reviews_collection,
    tasks_collection,
    users_collection,
)
from app.infrastructure.database.repositories.authz_grant_repository import (
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.infrastructure.observability import get_correlation_id
from app.infrastructure.security.audit_logger import record_auth_event
from app.modules.authorization import (
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    ResourceType,
    RoleId,
    normalize_legacy_roles,
    validate_admin_role_or_status_change,
)
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.domain import AccountStatus
from app.modules.identity.session_domain import SessionRevocationReason
from app.modules.identity.session_service import SessionRevocationService
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType
from app.modules.organizations.domain import OrganizationStatus
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.repositories import OrganizationListQuery
from app.schemas.organization_schema import (
    AdminOrganizationDetailResponse,
    AdminOrganizationItemResponse,
    AdminOrganizationListResponse,
    OrganizationResponse,
    OrganizationSettingsResponse,
    OrganizationSuspendRequest,
)
from app.shared.errors import NotFoundError, ValidationError
from app.utils.auth import get_current_user
from app.utils.helpers import parse_object_id, serialize_application, serialize_task, serialize_user
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pymongo.database import Database

logger = logging.getLogger(__name__)
from app.routes.authz_routes import admin_authz_router

router = APIRouter(prefix="/admin", tags=["Admin"])
router.include_router(admin_authz_router)

_VALID_ADMIN_SUBROLES = ("SUPER_ADMIN", "ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN")


def _active_admin_db():
    from app.database import db_manager

    return getattr(users_collection, "database", None) or db_manager.get_database()


def _count_active_super_admins(active_db) -> int:
    ids = {
        str(doc["_id"])
        for doc in users_collection.find(
            {
                "status": "Active",
                "$or": [
                    {"role": "SUPER_ADMIN"},
                    {"role": "ADMIN", "admin_role": "SUPER_ADMIN"},
                ],
            },
            {"_id": 1},
        )
    }
    for grant in MongoRoleGrantRepository(active_db).list_grants(role_id=RoleId.SUPER_ADMIN):
        row = users_collection.find_one({"_id": parse_object_id(grant.user_id)}, {"status": 1}) if len(grant.user_id) == 24 else None
        if row and str(row.get("status") or "").strip().lower() == "active":
            ids.add(str(grant.user_id))
    return len(ids)


def _target_admin_roles(active_db, user_doc: dict) -> tuple[RoleId, ...]:
    roles = list(
        normalize_legacy_roles(
            role=user_doc.get("role"),
            admin_role=user_doc.get("admin_role"),
        )
    )
    grants = MongoRoleGrantRepository(active_db).list_grants_for_user(
        str(user_doc.get("_id") or ""),
    )
    for g in grants:
        if g.role_id is not None and g.role_id not in roles:
            roles.append(g.role_id)
    return tuple(roles)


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
def admin_dashboard(
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.ADMIN_DASHBOARD,
        )
    ),
):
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
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.USER_ACCOUNT,
        )
    ),
    _list_perm: PolicyDecision = Depends(
        require_permission(
            Permission.USER_ACCOUNT_LIST,
            resource_type=ResourceType.USER_ACCOUNT,
        )
    ),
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
def suspend_user(
    user_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _perm: PolicyDecision = Depends(
        require_permission(
            Permission.USER_ACCOUNT_SUSPEND,
            resource_type=ResourceType.USER_ACCOUNT,
        )
    ),
):
    user = users_collection.find_one({"_id": parse_object_id(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if str(user["_id"]) == str(current_user["_id"]):
        raise HTTPException(status_code=400, detail="Admins cannot suspend themselves")

    active_db = _active_admin_db()
    if str(user.get("role") or "").upper() in ("ADMIN", "SUPER_ADMIN"):
        validate_admin_role_or_status_change(
            actor=principal,
            target_user_id=str(user["_id"]),
            target_current_roles=_target_admin_roles(active_db, user),
            required_permission=Permission.ADMIN_ACCOUNT_SUSPEND,
            active_super_admin_count=_count_active_super_admins(active_db),
            new_status="Suspended",
        )

    now = datetime.now(timezone.utc)
    users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": {"status": "Suspended", "updated_at": now}},
    )
    MongoPolicyVersionRepository(active_db).bump_policy_version(
        updated_by=str(current_user["_id"]),
        reason="user_suspended",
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
def activate_user(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _perm: PolicyDecision = Depends(
        require_permission(
            Permission.USER_ACCOUNT_ACTIVATE,
            resource_type=ResourceType.USER_ACCOUNT,
        )
    ),
):
    user = users_collection.find_one({"_id": parse_object_id(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    active_db = _active_admin_db()
    if str(user.get("role") or "").upper() in ("ADMIN", "SUPER_ADMIN"):
        validate_admin_role_or_status_change(
            actor=principal,
            target_user_id=str(user["_id"]),
            target_current_roles=_target_admin_roles(active_db, user),
            required_permission=Permission.ADMIN_ACCOUNT_ACTIVATE,
            active_super_admin_count=_count_active_super_admins(active_db),
            new_status="Active",
        )

    users_collection.update_one({"_id": user["_id"]}, {"$set": {"status": "Active"}})
    MongoPolicyVersionRepository(active_db).bump_policy_version(
        updated_by=str(current_user["_id"]),
        reason="user_activated",
    )
    _audit(str(current_user["_id"]), "ACTIVATE_USER", user_id, f"Activated {user.get('email')}")
    return {"message": "User activated"}


# ── Tasks ─────────────────────────────────────────────────────────────────────
@router.get("/tasks")
def get_all_tasks(
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
    _task_perm: PolicyDecision = Depends(
        require_permission(Permission.TASK_LIST, resource_type=ResourceType.TASK)
    ),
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
def admin_cancel_task(
    task_id: str,
    current_user: dict = Depends(get_current_user),
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
    _cancel_perm: PolicyDecision = Depends(
        require_permission(Permission.TASK_CANCEL, resource_type=ResourceType.TASK)
    ),
):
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
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.APPLICATION,
        )
    ),
    _app_perm: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_LIST,
            resource_type=ResourceType.APPLICATION,
        )
    ),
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
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.REVIEW,
        )
    ),
    _rev_perm: PolicyDecision = Depends(
        require_permission(
            Permission.REVIEW_READ,
            resource_type=ResourceType.REVIEW,
        )
    ),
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
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.AUDIT_LOG,
        )
    ),
    _audit_perm: PolicyDecision = Depends(
        require_permission(
            Permission.AUDIT_LOG_READ,
            resource_type=ResourceType.AUDIT_LOG,
        )
    ),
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
    _sec_perm: PolicyDecision = Depends(
        require_permission(
            Permission.SECURITY_AUDIT_READ,
            resource_type=ResourceType.SECURITY_AUDIT,
        )
    ),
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
    _dash_perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_DASHBOARD_READ,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
    _worker_perm: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_READ,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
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
def get_all_admins(
    _perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_ACCOUNT_LIST,
            resource_type=ResourceType.ADMIN_ACCOUNT,
        )
    ),
):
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
    current_user: dict = Depends(get_current_user),
    _perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_ACCOUNT_CREATE,
            resource_type=ResourceType.ADMIN_ACCOUNT,
        )
    ),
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

    if admin_role not in _VALID_ADMIN_SUBROLES:
        raise HTTPException(status_code=400, detail="Invalid admin role")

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
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _perm: PolicyDecision = Depends(
        require_permission(
            Permission.ADMIN_ACCOUNT_UPDATE,
            resource_type=ResourceType.ADMIN_ACCOUNT,
        )
    ),
):
    """
    Super Admin updates another administrator's permission role.
    """
    new_role = str(payload.get("admin_role", "")).strip().upper()
    if new_role not in _VALID_ADMIN_SUBROLES:
        raise HTTPException(status_code=400, detail="Invalid admin role")

    admin = users_collection.find_one({"_id": parse_object_id(admin_id)})
    if not admin or admin.get("role") not in ("ADMIN", "SUPER_ADMIN"):
        raise HTTPException(status_code=404, detail="Admin account not found")

    active_db = _active_admin_db()
    validate_admin_role_or_status_change(
        actor=principal,
        target_user_id=str(admin["_id"]),
        target_current_roles=_target_admin_roles(active_db, admin),
        required_permission=Permission.ADMIN_ACCOUNT_UPDATE,
        active_super_admin_count=_count_active_super_admins(active_db),
        new_role=RoleId(new_role),
    )

    users_collection.update_one(
        {"_id": admin["_id"]},
        {"$set": {"admin_role": new_role, "updated_at": datetime.utcnow()}},
    )
    MongoPolicyVersionRepository(active_db).bump_policy_version(
        updated_by=str(current_user["_id"]),
        reason="admin_role_updated",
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
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _perm: PolicyDecision = Depends(
        require_any_permission(
            (Permission.ADMIN_ACCOUNT_SUSPEND, Permission.ADMIN_ACCOUNT_ACTIVATE),
            resource_type=ResourceType.ADMIN_ACCOUNT,
        )
    ),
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

    active_db = _active_admin_db()
    required_perm = (
        Permission.ADMIN_ACCOUNT_SUSPEND
        if new_status == "Suspended"
        else Permission.ADMIN_ACCOUNT_ACTIVATE
    )
    validate_admin_role_or_status_change(
        actor=principal,
        target_user_id=str(admin["_id"]),
        target_current_roles=_target_admin_roles(active_db, admin),
        required_permission=required_perm,
        active_super_admin_count=_count_active_super_admins(active_db),
        new_status=new_status,
    )

    now = datetime.now(timezone.utc)
    users_collection.update_one(
        {"_id": admin["_id"]},
        {"$set": {"status": new_status, "updated_at": now}},
    )
    MongoPolicyVersionRepository(active_db).bump_policy_version(
        updated_by=str(current_user["_id"]),
        reason="admin_status_updated",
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


def _admin_org_db(auth_db: Database) -> Database:
    return resolve_collection_org_db(auth_db, users_collection)


def _admin_lifecycle_service(active_db: Database, app_settings: EnterpriseSettings) -> OrganizationLifecycleService:
    return OrganizationLifecycleService(
        org_repo=MongoOrganizationRepository(active_db),
        membership_repo=MongoMembershipRepository(active_db),
        settings_repo=MongoOrganizationSettingsRepository(active_db),
        stats_repo=MongoScopedResourceStatsRepository(active_db),
        audit_repo=MongoOrgAuditRepository(active_db),
        default_retention_days=app_settings.organizations.deletion_retention_days,
    )


def _record_admin_oversight_log(active_db: Database, admin_id: str, action: str, target: str, detail: str) -> None:
    active_db["audit_log"].insert_one(
        {
            "admin_id": admin_id,
            "action": action,
            "target": target,
            "detail": detail,
            "created_at": datetime.now(timezone.utc),
        }
    )


@router.get("/organizations", response_model=AdminOrganizationListResponse)
def list_platform_organizations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    org_status: OrganizationStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=80),
    auth_db: Database = Depends(get_org_db),
    _dash_perm: PolicyDecision = Depends(
        require_permission(Permission.ADMIN_DASHBOARD_READ, resource_type=ResourceType.ORGANIZATION)
    ),
    _list_perm: PolicyDecision = Depends(
        require_permission(Permission.ORGANIZATION_LIST, resource_type=ResourceType.ORGANIZATION)
    ),
) -> AdminOrganizationListResponse:
    """List multi-tenant organizations and lifecycle metrics for authorized platform oversight admins."""
    active_db = _admin_org_db(auth_db)
    org_repo = MongoOrganizationRepository(active_db)
    mem_repo = MongoMembershipRepository(active_db)
    invite_repo = MongoInvitationRepository(active_db)
    stats_repo = MongoScopedResourceStatsRepository(active_db)

    page_res = org_repo.list_all(
        OrganizationListQuery(page=page, page_size=page_size, status=org_status, search=search)
    )
    items: list[AdminOrganizationItemResponse] = []
    for org in page_res.items:
        counts = stats_repo.get_org_usage_counts(org.organization_id)
        items.append(
            AdminOrganizationItemResponse(
                organization=OrganizationResponse.from_entity(org),
                member_count=mem_repo.count_active_members(org.organization_id),
                pending_invite_count=invite_repo.count_pending_for_org(org.organization_id),
                active_tasks_count=counts.get("active_tasks", 0),
                total_tasks_count=counts.get("total_tasks", 0),
                storage_files_count=counts.get("storage_files", 0),
            )
        )
    status_counts = org_repo.count_by_status()
    lifecycle_metrics = {
        "total": sum(status_counts.values()),
        "active": status_counts.get(OrganizationStatus.ACTIVE.value, 0),
        "suspended": status_counts.get(OrganizationStatus.SUSPENDED.value, 0),
        "archived": status_counts.get(OrganizationStatus.ARCHIVED.value, 0),
        "deletion_pending": status_counts.get(OrganizationStatus.DELETION_PENDING.value, 0),
    }
    return AdminOrganizationListResponse(
        items=items,
        meta=PaginationMeta(
            page=page_res.page,
            page_size=page_res.page_size,
            total=page_res.total,
            total_pages=page_res.total_pages,
        ),
        status_counts=status_counts,
        lifecycle_metrics=lifecycle_metrics,
    )


@router.get("/organizations/{org_id}", response_model=AdminOrganizationDetailResponse)
def inspect_platform_organization(
    org_id: str,
    x_support_reason: str | None = Header(default=None, alias="X-Support-Reason"),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    auth_db: Database = Depends(get_org_db),
    _dash_perm: PolicyDecision = Depends(
        require_permission(Permission.ADMIN_DASHBOARD_READ, resource_type=ResourceType.ORGANIZATION)
    ),
    _read_perm: PolicyDecision = Depends(
        require_permission(Permission.ORGANIZATION_READ, resource_type=ResourceType.ORGANIZATION)
    ),
) -> AdminOrganizationDetailResponse:
    """Inspect a tenant workspace for platform support with mandatory reason audit logging."""
    cleaned_reason = (x_support_reason or "").strip()
    if len(cleaned_reason) < 8:
        raise ValidationError(
            "X-Support-Reason header of at least 8 characters is required for platform support access",
            code="support_reason_required",
        )

    active_db = _admin_org_db(auth_db)
    org_repo = MongoOrganizationRepository(active_db)
    org = org_repo.get_by_id(org_id)
    if org is None:
        raise NotFoundError("Organization not found", code="organization_not_found")

    mem_repo = MongoMembershipRepository(active_db)
    invite_repo = MongoInvitationRepository(active_db)
    stats_repo = MongoScopedResourceStatsRepository(active_db)
    settings_repo = MongoOrganizationSettingsRepository(active_db)
    audit_repo = MongoOrgAuditRepository(active_db)

    org_settings = settings_repo.get_by_org_id(org.organization_id) or OrganizationSettings(
        organization_id=org.organization_id,
        updated_at=org.updated_at,
    )
    counts = stats_repo.get_org_usage_counts(org.organization_id)
    cid_raw = get_correlation_id()
    cid = None if cid_raw in ("", "-") else cid_raw
    recorded = audit_repo.append_event(
        OrgAuditEvent(
            event_id=f"oae_{uuid.uuid4().hex}",
            organization_id=org.organization_id,
            event_type=OrgAuditEventType.SUPPORT_ACCESS_GRANTED,
            actor_user_id=principal.user_id or "",
            target_resource_id=org.organization_id,
            scope_source="platform_admin_oversight",
            correlation_id=cid,
            support_reason=cleaned_reason[:240],
            metadata={"status": org.status.value, "reason_length": len(cleaned_reason)},
        )
    )
    _record_admin_oversight_log(
        active_db,
        principal.user_id or "",
        "ORG_SUPPORT_INSPECT",
        org.organization_id,
        f"Support inspection on {org.slug}",
    )

    return AdminOrganizationDetailResponse(
        organization=OrganizationResponse.from_entity(org),
        settings=OrganizationSettingsResponse.from_entity(org_settings),
        member_count=mem_repo.count_active_members(org.organization_id),
        pending_invite_count=invite_repo.count_pending_for_org(org.organization_id),
        active_tasks_count=counts.get("active_tasks", 0),
        total_tasks_count=counts.get("total_tasks", 0),
        storage_files_count=counts.get("storage_files", 0),
        support_reason=recorded.support_reason or cleaned_reason[:240],
        audit_event_count=audit_repo.count_events_for_org(org.organization_id),
    )


@router.post("/organizations/{org_id}/suspend", response_model=OrganizationResponse)
def admin_suspend_organization(
    org_id: str,
    payload: OrganizationSuspendRequest,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    auth_db: Database = Depends(get_org_db),
    app_settings: EnterpriseSettings = Depends(get_settings),
    _dash_perm: PolicyDecision = Depends(
        require_permission(Permission.ADMIN_DASHBOARD_READ, resource_type=ResourceType.ORGANIZATION)
    ),
    _suspend_perm: PolicyDecision = Depends(
        require_permission(Permission.ORGANIZATION_SUSPEND, resource_type=ResourceType.ORGANIZATION)
    ),
) -> OrganizationResponse:
    """Platform oversight suspension of an active organization workspace."""
    active_db = _admin_org_db(auth_db)
    svc = _admin_lifecycle_service(active_db, app_settings)
    cid_raw = get_correlation_id()
    saved = svc.suspend_organization(
        principal=principal,
        organization_id=org_id,
        reason=payload.reason,
        allow_platform_admin=True,
        correlation_id=None if cid_raw in ("", "-") else cid_raw,
    )
    _record_admin_oversight_log(
        active_db,
        principal.user_id or "",
        "ORG_SUSPEND",
        saved.organization_id,
        f"Suspended organization {saved.slug}",
    )
    return OrganizationResponse.from_entity(saved)


@router.post("/organizations/{org_id}/reactivate", response_model=OrganizationResponse)
def admin_reactivate_organization(
    org_id: str,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    auth_db: Database = Depends(get_org_db),
    app_settings: EnterpriseSettings = Depends(get_settings),
    _dash_perm: PolicyDecision = Depends(
        require_permission(Permission.ADMIN_DASHBOARD_READ, resource_type=ResourceType.ORGANIZATION)
    ),
    _activate_perm: PolicyDecision = Depends(
        require_permission(Permission.ORGANIZATION_ACTIVATE, resource_type=ResourceType.ORGANIZATION)
    ),
) -> OrganizationResponse:
    """Platform oversight reactivation of a suspended or deletion-pending organization."""
    active_db = _admin_org_db(auth_db)
    svc = _admin_lifecycle_service(active_db, app_settings)
    cid_raw = get_correlation_id()
    saved = svc.reactivate_organization(
        principal=principal,
        organization_id=org_id,
        allow_platform_admin=True,
        correlation_id=None if cid_raw in ("", "-") else cid_raw,
    )
    _record_admin_oversight_log(
        active_db,
        principal.user_id or "",
        "ORG_REACTIVATE",
        saved.organization_id,
        f"Reactivated organization {saved.slug}",
    )
    return OrganizationResponse.from_entity(saved)


