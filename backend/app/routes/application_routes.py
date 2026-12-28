"""
Application routes: workers apply, clients accept/reject.
Atomic accept prevents race conditions (only one worker accepted per task).
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo import ReturnDocument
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
    get_optional_tenant_context,
    get_org_db,
    resolve_collection_org_db,
)
from app.database import applications_collection, tasks_collection
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.modules.authorization import (
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
)
from app.modules.authorization.engine import AuthorizationPolicyEngine
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.membership import MemberRole
from app.modules.organizations.scoping import apply_scoped_resource_filter
from app.schemas.application_schema import ApplicationCreateSchema
from app.utils.auth import get_current_user
from app.utils.helpers import (
    TASK_STATUS,
    create_notification,
    notify_admins,
    parse_object_id,
    serialize_application,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/applications", tags=["Applications"])


# ── Apply for a Task ──────────────────────────────────────────────────────────
@router.post("/")
def apply_for_task(
    data: ApplicationCreateSchema,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_APPLY,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(data.task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
        allow_non_active_org=False,
        allow_external_marketplace=True,
        visibility=task.get("visibility"),
        check_external_apply_policy=True,
    )

    if task.get("status") != TASK_STATUS["OPEN"]:
        raise HTTPException(status_code=400, detail="This task is not accepting applications")

    worker_id = str(current_user["_id"])

    # Workers cannot apply for tasks they own (shouldn't happen but safety check)
    if task.get("client_id") == worker_id:
        raise HTTPException(status_code=400, detail="You cannot apply for your own task")

    # Duplicate check (also enforced by unique index)
    existing = applications_collection.find_one({"task_id": data.task_id, "worker_id": worker_id})
    if existing:
        raise HTTPException(status_code=400, detail="You have already applied for this task")

    worker_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    app_doc = {
        "task_id": data.task_id,
        "task_title": task.get("title", ""),
        "task_category": task.get("category", ""),
        "task_budget": task.get("budget", 0),
        "worker_id": worker_id,
        "worker_name": worker_name,
        "worker_email": current_user.get("email", ""),
        "worker_phone": current_user.get("phone", ""),
        "worker_district": current_user.get("district", ""),
        "worker_skills": current_user.get("skills", []),
        "worker_rating": current_user.get("average_rating", 0.0),
        "client_id": task.get("client_id", ""),
        "organization_id": task.get("organization_id"),
        "proposal_message": data.proposal_message or "",
        "proposed_price": data.proposed_price,
        "status": "APPLIED",
        "applied_at": datetime.utcnow(),
    }

    try:
        result = applications_collection.insert_one(app_doc)
    except Exception:
        raise HTTPException(status_code=400, detail="You have already applied for this task")

    # Increment application_count on task
    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$inc": {"application_count": 1}},
    )

    create_notification(
        task.get("client_id"),
        f"{worker_name} applied for your task '{task.get('title')}'.",
        "APPLICATION",
    )
    notify_admins(f"{worker_name} applied for task '{task.get('title')}'.", "APPLICATION")

    app_doc["_id"] = result.inserted_id
    return {"message": "Applied successfully", "application": serialize_application(app_doc)}


# ── My Applications (Worker) ──────────────────────────────────────────────────
@router.get("/my-applications")
def get_my_applications(
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.APPLICATION,
        )
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    worker_id = str(current_user["_id"])
    scoped_db = resolve_collection_org_db(auth_db, applications_collection)
    query: dict = {"worker_id": worker_id}
    if tenant_ctx.verified_by_server and tenant_ctx.organization_id:
        authorize_scoped_record_access(
            auth_db=scoped_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=tenant_ctx.organization_id,
            tenant_permission=Permission.ORGANIZATION_READ,
            allow_non_active_org=True,
        )
        query = apply_scoped_resource_filter(query, organization_id=tenant_ctx.organization_id)
    skip = (page - 1) * limit
    total = applications_collection.count_documents(query)
    apps = [
        serialize_application(a)
        for a in applications_collection.find(query)
        .sort("applied_at", -1).skip(skip).limit(limit)
    ]
    return {"applications": apps, "total": total, "page": page, "limit": limit}


# ── Accept Application ────────────────────────────────────────────────────────
@router.put("/{application_id}/accept")
def accept_application(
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
    application = applications_collection.find_one({"_id": parse_object_id(application_id)})
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    task_id = application.get("task_id")
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=application.get("organization_id") or task.get("organization_id"),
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
            owner_id=application.get("client_id"),
            assigned_worker_id=application.get("worker_id"),
        ),
        request=request,
    )

    if application.get("status") != "APPLIED":
        raise HTTPException(
            status_code=400,
            detail=f"Application status is already {application.get('status')}",
        )

    if task.get("status") != TASK_STATUS["OPEN"]:
        raise HTTPException(status_code=400, detail="This task already has an accepted worker")

    # ── Atomic accept — prevents two simultaneous accepts ─────────────────────
    updated_task = tasks_collection.find_one_and_update(
        {"_id": task["_id"], "status": TASK_STATUS["OPEN"]},
        {
            "$set": {
                "status": TASK_STATUS["ASSIGNED"],
                "assigned_worker_id": application.get("worker_id"),
                "assigned_worker_name": application.get("worker_name"),
                "assigned_at": datetime.utcnow(),
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if not updated_task:
        raise HTTPException(status_code=409, detail="Task was already assigned. Refresh and try again.")

    # Accept this application
    applications_collection.update_one(
        {"_id": application["_id"]},
        {"$set": {"status": "ACCEPTED"}},
    )

    # Reject all other applications for this task
    applications_collection.update_many(
        {"task_id": task_id, "_id": {"$ne": application["_id"]}},
        {"$set": {"status": "REJECTED"}},
    )

    create_notification(
        application.get("worker_id"),
        f"Your application for '{application.get('task_title')}' was accepted! You have been assigned to this job.",
        "APPLICATION",
    )

    return {"message": "Application accepted. Worker assigned to task."}


# ── Reject Application ────────────────────────────────────────────────────────
@router.put("/{application_id}/reject")
def reject_application(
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
    application = applications_collection.find_one({"_id": parse_object_id(application_id)})
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    task = tasks_collection.find_one({"_id": parse_object_id(application.get("task_id", ""))}) if application.get("task_id") else None
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=application.get("organization_id") or (task or {}).get("organization_id"),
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
            owner_id=application.get("client_id"),
            assigned_worker_id=application.get("worker_id"),
        ),
        request=request,
    )

    if application.get("status") not in ("APPLIED",):
        raise HTTPException(status_code=400, detail="Only APPLIED applications can be rejected")

    applications_collection.update_one(
        {"_id": application["_id"]},
        {"$set": {"status": "REJECTED"}},
    )

    create_notification(
        application.get("worker_id"),
        f"Your application for '{application.get('task_title')}' was not accepted this time.",
        "APPLICATION",
    )

    return {"message": "Application rejected"}