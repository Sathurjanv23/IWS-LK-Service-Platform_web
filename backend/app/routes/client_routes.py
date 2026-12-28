"""
Client routes: Dashboard statistics, task management for clients, applications review, top workers.
"""

import logging
from datetime import datetime
from typing import Optional, List

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.database import Database

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authz_audit_logger,
    get_authorization_engine,
    get_policy_principal,
    require_permission,
)
from app.bootstrap.org_providers import (
    authorize_scoped_record_access,
    authorize_tenant_resource_creation,
    get_optional_tenant_context,
    get_org_db,
    resolve_collection_org_db,
)
from app.database import (
    applications_collection,
    reviews_collection,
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
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.membership import MemberRole
from app.modules.organizations.scoping import apply_scoped_resource_filter, apply_task_tenant_filter
from app.schemas.task_schema import TaskCreateSchema
from app.utils.auth import get_current_user
from app.utils.helpers import (
    TASK_STATUS,
    create_notification,
    notify_admins,
    parse_object_id,
    serialize_application,
    serialize_task,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/client", tags=["Client"])


def _is_admin_principal(principal: PolicyPrincipal) -> bool:
    return any(
        ROLE_CATALOG[role].is_admin
        for role in effective_roles_for_principal(principal)
        if role in ROLE_CATALOG
    )


# ── Client Dashboard Stats ───────────────────────────────────────────────────
@router.get("/dashboard")
def get_client_dashboard(
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.CLIENT_DASHBOARD_READ,
            resource_type=ResourceType.CLIENT_DASHBOARD,
        )
    ),
):
    """
    Returns real dashboard statistics for the authenticated client.
    Admins see global stats when querying this endpoint.
    """
    client_id = str(current_user["_id"])
    is_admin = _is_admin_principal(principal)
    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)

    if tenant_ctx.verified_by_server and tenant_ctx.organization_id:
        authorize_scoped_record_access(
            auth_db=scoped_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=tenant_ctx.organization_id,
            tenant_permission=Permission.ORGANIZATION_READ,
            allow_non_active_org=True,
        )
        query = apply_task_tenant_filter({}, organization_id=tenant_ctx.organization_id)
        app_query: dict = apply_scoped_resource_filter({"status": "APPLIED"}, organization_id=tenant_ctx.organization_id)
    else:
        query = {} if is_admin else {"client_id": client_id}
        query = apply_task_tenant_filter(query, organization_id=None)
        app_query = {"status": "APPLIED"}
        if not is_admin:
            app_query["client_id"] = client_id
        app_query = apply_scoped_resource_filter(app_query, organization_id=None)

    tasks_posted = tasks_collection.count_documents(query)
    open_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["OPEN"]})
    assigned_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["ASSIGNED"]})
    worker_completed_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["WORKER_COMPLETED"]})
    completed_tasks = tasks_collection.count_documents({**query, "status": TASK_STATUS["COMPLETED"]})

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
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.CLIENT_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
    status: Optional[str] = Query(None),
):
    """
    Returns the list of tasks posted by the authenticated client.
    """
    client_id = str(current_user["_id"])
    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    if tenant_ctx.verified_by_server and tenant_ctx.organization_id:
        authorize_scoped_record_access(
            auth_db=scoped_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=tenant_ctx.organization_id,
            tenant_permission=Permission.TASK_LIST,
            allow_non_active_org=True,
        )
        query = apply_task_tenant_filter({}, organization_id=tenant_ctx.organization_id)
    else:
        query = {} if _is_admin_principal(principal) else {"client_id": client_id}
        query = apply_task_tenant_filter(query, organization_id=None)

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
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_CREATE, resource_type=ResourceType.TASK)
    ),
):
    """
    Creates a new task posted by the client.
    """
    owner_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip() or "Client"
    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    organization_id, visibility = authorize_tenant_resource_creation(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        permission=Permission.TASK_CREATE,
        requested_visibility=data.visibility,
    )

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
        "organization_id": organization_id,
        "visibility": visibility,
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
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_LIST,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    """
    Returns all job applications submitted for a specific task.
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
        tenant_permission=Permission.TASK_LIST,
        allow_non_active_org=True,
        allow_platform_admin=_is_admin_principal(principal),
    )
    rel = (
        RelationshipPredicate.ANY
        if org_role in (MemberRole.OWNER, MemberRole.ADMIN)
        else RelationshipPredicate.ADMIN_OR_TASK_OWNER
    )

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.APPLICATION_LIST,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.APPLICATION,
            resource_id=task_id,
            owner_id=task.get("client_id"),
        ),
        request=request,
    )

    apps = [
        serialize_application(a)
        for a in applications_collection.find({"task_id": task_id}).sort("applied_at", -1)
    ]
    return apps


# ── Accept Application ───────────────────────────────────────────────────────
@router.put("/applications/{application_id}/accept")
def accept_client_application(
    application_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_ACCEPT,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    """
    Client accepts a worker application. Atomically updates task and application status.
    """
    app_obj_id = parse_object_id(application_id)
    app = applications_collection.find_one({"_id": app_obj_id})
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    task = tasks_collection.find_one({"_id": parse_object_id(app["task_id"])})
    if not task:
        raise HTTPException(status_code=404, detail="Associated task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=app.get("organization_id") or task.get("organization_id"),
        tenant_permission=Permission.TASK_UPDATE,
        allow_non_active_org=False,
    )
    rel = (
        RelationshipPredicate.ANY
        if org_role in (MemberRole.OWNER, MemberRole.ADMIN)
        else RelationshipPredicate.ADMIN_OR_TASK_OWNER
    )

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.APPLICATION_ACCEPT,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.APPLICATION,
            resource_id=application_id,
            owner_id=app.get("client_id"),
        ),
        request=request,
    )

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
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_REJECT,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    """
    Client rejects a worker application.
    """
    app_obj_id = parse_object_id(application_id)
    app = applications_collection.find_one({"_id": app_obj_id})
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    task_doc = tasks_collection.find_one({"_id": parse_object_id(app["task_id"])}) if app.get("task_id") else None
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=app.get("organization_id") or (task_doc or {}).get("organization_id"),
        tenant_permission=Permission.TASK_UPDATE,
        allow_non_active_org=False,
    )
    rel = (
        RelationshipPredicate.ANY
        if org_role in (MemberRole.OWNER, MemberRole.ADMIN)
        else RelationshipPredicate.ADMIN_OR_TASK_OWNER
    )

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.APPLICATION_REJECT,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.APPLICATION,
            resource_id=application_id,
            owner_id=app.get("client_id"),
        ),
        request=request,
    )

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
    _decision: PolicyDecision = Depends(
        require_permission(Permission.PROFILE_READ, resource_type=ResourceType.WORKER_PROFILE)
    ),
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
