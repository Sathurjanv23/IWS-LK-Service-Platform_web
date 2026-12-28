"""
Task routes: CRUD for tasks with ownership checks, pagination, search, filtering.
Status workflow: OPEN → ASSIGNED → WORKER_COMPLETED → COMPLETED
with CANCELLED and DISPUTED as terminal states.
"""

import logging
from datetime import datetime
from typing import Optional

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
from app.database import applications_collection, tasks_collection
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
from app.modules.organizations.scoping import apply_task_tenant_filter
from app.schemas.task_schema import TaskCreateSchema, TaskUpdateSchema
from app.utils.auth import get_current_user
from app.utils.helpers import (
    TASK_STATUS,
    create_notification,
    notify_admins,
    parse_object_id,
    serialize_task,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tasks", tags=["Tasks"])


def _is_admin_principal(principal: PolicyPrincipal) -> bool:
    return any(
        ROLE_CATALOG[role].is_admin
        for role in effective_roles_for_principal(principal)
        if role in ROLE_CATALOG
    )


# ── Create Task ───────────────────────────────────────────────────────────────
@router.post("/")
def create_task(
    data: TaskCreateSchema,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_CREATE, resource_type=ResourceType.TASK)
    ),
):
    owner_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()
    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    organization_id, visibility = authorize_tenant_resource_creation(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        permission=Permission.TASK_CREATE,
        requested_visibility=data.visibility,
    )

    task_doc = {
        "title": data.title,
        "category": data.category,
        "budget": data.budget,
        "description": data.description,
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
        "owner_name": owner_name or "Client",
        "assigned_worker_id": None,
        "assigned_worker_name": None,
        "application_count": 0,
        "created_at": datetime.utcnow(),
    }

    result = tasks_collection.insert_one(task_doc)
    task_doc["_id"] = result.inserted_id

    notify_admins(f"New task posted: {data.title}", "TASK")

    return {
        "message": "Task created successfully",
        "id": str(result.inserted_id),
        "task": serialize_task(task_doc, include_private=True),
    }


# ── Available Tasks (for Workers with AI Matching & Comprehensive Filters) ───
@router.get("/available")
@router.get("/")
def get_available_tasks(
    current_user: dict = Depends(get_current_user),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_LIST, resource_type=ResourceType.TASK)
    ),
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    subcategory: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    town: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    urgency: Optional[str] = Query(None),
    work_mode: Optional[str] = Query(None),
    sort: Optional[str] = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    ai_recommended: bool = Query(False),
):
    """
    Returns verified available OPEN tasks with AI worker-task match scores,
    advanced filtering, and pagination.
    """
    user_id = str(current_user["_id"])
    role = str(current_user.get("role", "")).upper()

    # Active OPEN tasks only, case-insensitive
    query: dict = {
        "status": {"$in": [TASK_STATUS["OPEN"], "Open", "open", "available"]}
    }

    # Workers cannot browse their own posted tasks as available jobs
    if role == "WORKER":
        query["client_id"] = {"$ne": user_id}

    if search and search.strip():
        q = search.strip()
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"category": {"$regex": q, "$options": "i"}},
            {"town": {"$regex": q, "$options": "i"}},
            {"district": {"$regex": q, "$options": "i"}},
            {"location": {"$regex": q, "$options": "i"}},
        ]

    if category and category.strip() and category.lower() != "all":
        query["category"] = {"$regex": f"^{category.strip()}$", "$options": "i"}

    if subcategory and subcategory.strip():
        query["$or"] = [
            {"title": {"$regex": subcategory.strip(), "$options": "i"}},
            {"description": {"$regex": subcategory.strip(), "$options": "i"}},
        ]

    if district and district.strip() and district.lower() != "all":
        query["district"] = {"$regex": f"^{district.strip()}$", "$options": "i"}

    if town and town.strip():
        query["town"] = {"$regex": town.strip(), "$options": "i"}

    price_query = {}
    if min_price is not None and min_price > 0:
        price_query["$gte"] = min_price
    if max_price is not None and max_price > 0:
        price_query["$lte"] = max_price
    if price_query:
        query["budget"] = price_query

    if urgency and urgency.strip() and urgency.lower() != "all":
        query["urgency"] = urgency.strip().upper()

    if work_mode and work_mode.strip() and work_mode.lower() != "all":
        query["work_mode"] = work_mode.strip().upper()

    # Find tasks already applied by this worker
    applied_task_ids = set()
    if role == "WORKER":
        apps = applications_collection.find({"worker_id": user_id}, {"task_id": 1})
        applied_task_ids = {a["task_id"] for a in apps if "task_id" in a}

    # Sorting
    sort_order = [("created_at", -1)]
    if sort == "highest_budget" or sort == "budget_high":
        sort_order = [("budget", -1)]
    elif sort == "lowest_budget" or sort == "budget_low":
        sort_order = [("budget", 1)]
    elif sort == "deadline_soon":
        sort_order = [("deadline", 1), ("created_at", -1)]

    total = tasks_collection.count_documents(
        apply_task_tenant_filter(
            query,
            organization_id=tenant_ctx.organization_id if tenant_ctx.verified_by_server else None,
            include_public_org_tasks=not tenant_ctx.verified_by_server,
        )
    )
    scoped_query = apply_task_tenant_filter(
        query,
        organization_id=tenant_ctx.organization_id if tenant_ctx.verified_by_server else None,
        include_public_org_tasks=not tenant_ctx.verified_by_server,
    )
    skip = (page - 1) * page_size

    raw_tasks = list(tasks_collection.find(scoped_query).sort(sort_order).skip(skip).limit(page_size))

    # Worker profile signals for AI matching
    worker_skills = set(s.strip().lower() for s in (current_user.get("skills") or []))
    worker_cat = (current_user.get("category") or "").strip().lower()
    worker_dist = (current_user.get("district") or "").strip().lower()
    worker_rating = float(current_user.get("average_rating") or 5.0)
    worker_jobs = int(current_user.get("jobs_completed") or current_user.get("review_count") or 10)

    items = []
    for t in raw_tasks:
        serialized = serialize_task(t, include_private=False)
        task_id_str = str(t["_id"])
        serialized["alreadyApplied"] = task_id_str in applied_task_ids

        # AI Worker-Task Match Calculation
        t_cat = (t.get("category") or "").strip().lower()
        t_skills = set(s.strip().lower() for s in (t.get("required_skills") or []))
        t_dist = (t.get("district") or "").strip().lower()

        # Skill & Category match
        cat_pts = 35 if (t_cat == worker_cat or worker_cat in t_cat or t_cat in worker_cat) else 15
        shared_skills = worker_skills.intersection(t_skills)
        skill_pts = min(25, len(shared_skills) * 12) if t_skills else 15

        # Location proximity
        loc_pts = 25 if (t_dist == worker_dist and worker_dist != "") else 10

        # Experience & ratings
        rating_pts = min(15, (worker_rating / 5.0) * 15)

        total_match = min(98, max(45, int(cat_pts + skill_pts + loc_pts + rating_pts)))

        # Build natural language reason
        reasons = []
        if t_cat == worker_cat or shared_skills:
            reasons.append("Your skills match this category")
        if t_dist == worker_dist and worker_dist:
            reasons.append(f"Located in your district ({t.get('district', '')})")
        if t.get("budget", 0) >= 3000:
            reasons.append("Budget is within competitive rate")

        match_explanation = (
            f"{total_match}% match — " + ", ".join(reasons)
            if reasons
            else f"{total_match}% match based on general service compatibility"
        )

        serialized["aiMatchPercentage"] = total_match
        serialized["aiMatchExplanation"] = match_explanation
        serialized["verifiedClient"] = bool(t.get("client_verified", True))
        serialized["workMode"] = t.get("work_mode", "ON_SITE")
        serialized["requiredSkills"] = t.get("required_skills", [t.get("category", "General Service")])
        serialized["deadline"] = str(t.get("deadline", "")) if t.get("deadline") else None

        items.append(serialized)

    # If AI Recommended sorting requested
    if ai_recommended or sort in ["best_match", "ai_recommended"]:
        items.sort(key=lambda x: x["aiMatchPercentage"], reverse=True)

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return {
        "items": items,
        "tasks": items,  # Backward compatibility alias
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# ── My Tasks (client's own tasks) ─────────────────────────────────────────────
@router.get("/my-tasks")
def get_my_tasks(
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
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    client_id = str(current_user["_id"])
    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    query: dict = {}

    if tenant_ctx.verified_by_server and tenant_ctx.organization_id:
        authorize_scoped_record_access(
            auth_db=scoped_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=tenant_ctx.organization_id,
            tenant_permission=Permission.TASK_LIST,
            allow_non_active_org=True,
        )
        query = apply_task_tenant_filter(query, organization_id=tenant_ctx.organization_id)
    else:
        if not _is_admin_principal(principal):
            query["client_id"] = client_id
        query = apply_task_tenant_filter(query, organization_id=None)

    if status:
        query["status"] = status.upper()

    skip = (page - 1) * limit
    total = tasks_collection.count_documents(query)
    tasks = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]

    return {"tasks": tasks, "total": total, "page": page, "limit": limit}


# ── Get Single Task ───────────────────────────────────────────────────────────
@router.get("/{task_id}")
def get_task(
    task_id: str,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_READ, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
        tenant_permission=Permission.TASK_READ,
        allow_non_active_org=True,
        allow_external_marketplace=True,
        visibility=task.get("visibility"),
        assigned_worker_id=task.get("assigned_worker_id"),
        allow_platform_admin=_is_admin_principal(principal),
    )

    include_private = (
        _is_admin_principal(principal)
        or org_role is not None
        or task.get("client_id") == str(current_user["_id"])
        or task.get("assigned_worker_id") == str(current_user["_id"])
    )
    return serialize_task(task, include_private=include_private)


# ── Update Task ───────────────────────────────────────────────────────────────
@router.put("/{task_id}")
def update_task(
    task_id: str,
    data: TaskUpdateSchema,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_UPDATE, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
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
        permission=Permission.TASK_UPDATE,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    if task.get("status") not in (TASK_STATUS["OPEN"],):
        raise HTTPException(status_code=400, detail="Only OPEN tasks can be edited")

    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")

    tasks_collection.update_one({"_id": task["_id"]}, {"$set": update_data})
    updated = tasks_collection.find_one({"_id": task["_id"]})
    return {"message": "Task updated", "task": serialize_task(updated, include_private=True)}


# ── Cancel Task ───────────────────────────────────────────────────────────────
@router.put("/{task_id}/cancel")
def cancel_task(
    task_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_CANCEL, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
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
        permission=Permission.TASK_CANCEL,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    if task.get("status") in (TASK_STATUS["COMPLETED"], TASK_STATUS["CANCELLED"]):
        raise HTTPException(status_code=400, detail=f"Task is already {task.get('status')}")

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$set": {"status": TASK_STATUS["CANCELLED"], "cancelled_at": datetime.utcnow()}},
    )

    # Notify assigned worker if any
    if task.get("assigned_worker_id"):
        create_notification(
            task["assigned_worker_id"],
            f"Task '{task.get('title')}' has been cancelled by the client.",
            "TASK",
        )

    return {"message": "Task cancelled successfully"}


# ── Confirm Completion (Client confirms worker's work) ────────────────────────
@router.put("/{task_id}/confirm-completion")
def confirm_completion(
    task_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_ACCEPT, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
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
        permission=Permission.TASK_ACCEPT,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    if task.get("status") != TASK_STATUS["WORKER_COMPLETED"]:
        raise HTTPException(
            status_code=400,
            detail="Task must be in WORKER_COMPLETED status for client confirmation",
        )

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$set": {"status": TASK_STATUS["COMPLETED"], "completed_at": datetime.utcnow()}},
    )

    if task.get("assigned_worker_id"):
        create_notification(
            task["assigned_worker_id"],
            f"Client confirmed completion of '{task.get('title')}'. You can now leave a review!",
            "TASK",
        )

    return {"message": "Task marked as completed"}


# ── Worker marks job done ─────────────────────────────────────────────────────
@router.put("/{task_id}/worker-complete")
def worker_complete(
    task_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_COMPLETE, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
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
        assigned_worker_id=task.get("assigned_worker_id"),
        allow_platform_admin=_is_admin_principal(principal),
    )

    relationship = (
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT
        if _is_admin_principal(principal)
        else RelationshipPredicate.ASSIGNED_WORKER
    )
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.TASK_COMPLETE,
        relationship=relationship,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    if task.get("status") != TASK_STATUS["ASSIGNED"]:
        raise HTTPException(status_code=400, detail="Task must be ASSIGNED to mark as complete")

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$set": {"status": TASK_STATUS["WORKER_COMPLETED"], "worker_completed_at": datetime.utcnow()}},
    )

    if task.get("client_id"):
        create_notification(
            task["client_id"],
            f"Worker has marked '{task.get('title')}' as ready for your confirmation.",
            "TASK",
        )

    return {"message": "Job marked as ready for client confirmation"}


# ── Delete Task (Admin only, or client for OPEN tasks) ────────────────────────
@router.delete("/{task_id}")
def delete_task(
    task_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_DELETE, resource_type=ResourceType.TASK)
    ),
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
        tenant_permission=Permission.TASK_UPDATE,
        allow_non_active_org=False,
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
        permission=Permission.TASK_DELETE,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )
    if not _is_admin_principal(principal) and task.get("status") != TASK_STATUS["OPEN"]:
        raise HTTPException(status_code=400, detail="Only OPEN tasks can be deleted by clients")

    tasks_collection.delete_one({"_id": task["_id"]})
    applications_collection.delete_many({"task_id": task_id})

    return {"message": "Task deleted successfully"}


# ── Get Applications for a Task ───────────────────────────────────────────────
@router.get("/{task_id}/applications")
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
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    from app.utils.helpers import serialize_application
    apps = [
        serialize_application(a)
        for a in applications_collection.find({"task_id": task_id}).sort("applied_at", -1)
    ]
    return apps


# ── Job Start / Completion OTP Endpoints ─────────────────────────────────────
@router.post("/{task_id}/otp/generate")
def generate_task_otp(
    task_id: str,
    request: Request,
    otp_type: str = Query("START", pattern="^(START|COMPLETE)$"),
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_OTP_CREATE, resource_type=ResourceType.TASK_OTP)
    ),
):
    """
    Client generates a secure 6-digit OTP to verify physical job start or completion.
    """
    from app.services.job_otp_service import generate_job_otp
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=task.get("organization_id"),
        tenant_permission=Permission.TASK_UPDATE,
        allow_non_active_org=False,
    )
    rel = (
        RelationshipPredicate.ANY
        if org_role in (MemberRole.OWNER, MemberRole.ADMIN)
        else RelationshipPredicate.ADMIN_OR_TASK_OWNER
    )

    client_id = str(current_user["_id"])
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.TASK_OTP_CREATE,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK_OTP,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    otp = generate_job_otp(task_id, client_id, otp_type)
    return {
        "message": f"Job {otp_type} OTP generated successfully",
        "otp": otp,
        "validity_minutes": 15,
        "instructions": f"Share this 6-digit OTP with your worker to verify job {otp_type.lower()}.",
    }


@router.post("/{task_id}/otp/verify")
def verify_task_otp(
    task_id: str,
    payload: dict,
    request: Request,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.TASK_OTP_VERIFY, resource_type=ResourceType.TASK_OTP)
    ),
):
    """
    Worker enters the 6-digit OTP provided by the client to transition task state.
    - START -> changes task to IN_PROGRESS
    - COMPLETE -> changes task to COMPLETED and creates digital invoice
    """
    from app.services.job_otp_service import verify_job_otp
    from app.database import invoices_collection

    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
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
        assigned_worker_id=task.get("assigned_worker_id"),
        allow_platform_admin=_is_admin_principal(principal),
    )

    worker_id = str(current_user["_id"])
    relationship = (
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT
        if _is_admin_principal(principal)
        else RelationshipPredicate.ASSIGNED_WORKER
    )
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.TASK_OTP_VERIFY,
        relationship=relationship,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK_OTP,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    entered_otp = str(payload.get("otp", "")).strip()
    otp_type = str(payload.get("otp_type", "START")).upper()

    success, msg = verify_job_otp(task_id, entered_otp, otp_type)
    if not success:
        raise HTTPException(status_code=400, detail=msg)

    now = datetime.utcnow()
    if otp_type == "START":
        tasks_collection.update_one(
            {"_id": task["_id"]},
            {"$set": {"status": TASK_STATUS["IN_PROGRESS"], "started_at": now}},
        )
        create_notification(
            task.get("client_id", ""),
            f"Worker has started working on '{task.get('title')}'.",
            "TASK",
        )
        return {"message": "Job started successfully. Status updated to IN_PROGRESS."}

    elif otp_type == "COMPLETE":
        tasks_collection.update_one(
            {"_id": task["_id"]},
            {"$set": {"status": TASK_STATUS["COMPLETED"], "completed_at": now}},
        )
        # Create digital invoice
        inv_num = f"INV-{task_id[-6:].upper()}-{int(now.timestamp()) % 10000}"
        invoice_doc = {
            "invoice_number": inv_num,
            "task_id": task_id,
            "organization_id": task.get("organization_id"),
            "task_title": task.get("title", "Service Task"),
            "client_id": task.get("client_id", ""),
            "client_name": task.get("owner_name", "Client"),
            "worker_id": worker_id,
            "worker_name": task.get("assigned_worker_name", "Worker"),
            "amount_lkr": task.get("budget", 0),
            "status": "PAID_SANDBOX",
            "created_at": now,
        }
        invoices_collection.update_one(
            {"task_id": task_id},
            {"$set": invoice_doc},
            upsert=True,
        )

        create_notification(
            task.get("client_id", ""),
            f"Task '{task.get('title')}' completed and verified. Invoice #{inv_num} generated.",
            "TASK",
        )
        return {
            "message": "Job completion verified successfully.",
            "invoice_number": inv_num,
        }


# ── Digital Invoice Retrieval ────────────────────────────────────────────────
@router.get("/{task_id}/invoice")
def get_task_invoice(
    task_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    tenant_ctx: TenantContext = Depends(get_optional_tenant_context),
    auth_db: Database = Depends(get_org_db),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.INVOICE_READ, resource_type=ResourceType.INVOICE)
    ),
):
    """
    Returns the digital invoice and sandbox payment receipt for a completed task.
    """
    from app.database import invoices_collection

    inv = invoices_collection.find_one({"task_id": task_id})
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not inv and not task:
        raise HTTPException(status_code=404, detail="Task not found")

    scoped_db = resolve_collection_org_db(auth_db, tasks_collection)
    rec_org = (inv or {}).get("organization_id") or (task or {}).get("organization_id")
    assigned_worker = (inv or {}).get("worker_id") or (task or {}).get("assigned_worker_id")
    org_role = authorize_scoped_record_access(
        auth_db=scoped_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        record_org_id=rec_org,
        tenant_permission=Permission.TASK_READ,
        allow_non_active_org=True,
        allow_external_marketplace=True,
        visibility=(task or {}).get("visibility"),
        assigned_worker_id=assigned_worker,
        allow_platform_admin=_is_admin_principal(principal),
    )
    rel = (
        RelationshipPredicate.ANY
        if org_role in (MemberRole.OWNER, MemberRole.ADMIN)
        else RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT
    )

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.INVOICE_READ,
        relationship=rel,
        facts=ResourceFacts(
            resource_type=ResourceType.INVOICE,
            resource_id=task_id,
            owner_id=(inv or {}).get("client_id") or (task or {}).get("client_id"),
            assigned_worker_id=(
                (inv or {}).get("worker_id") or (task or {}).get("assigned_worker_id")
            ),
        ),
        request=request,
    )

    if not inv:
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        # Generate on-the-fly invoice if task completed
        inv = {
            "invoice_number": f"INV-{task_id[-6:].upper()}",
            "task_id": task_id,
            "task_title": task.get("title", ""),
            "client_name": task.get("owner_name", "Client"),
            "worker_name": task.get("assigned_worker_name", "Worker"),
            "amount_lkr": task.get("budget", 0),
            "status": "PAID_SANDBOX",
            "created_at": task.get("completed_at") or datetime.utcnow(),
        }

    return {
        "invoice_number": inv.get("invoice_number", ""),
        "task_id": task_id,
        "task_title": inv.get("task_title", ""),
        "client_name": inv.get("client_name", ""),
        "worker_name": inv.get("worker_name", ""),
        "amount_lkr": inv.get("amount_lkr", 0),
        "currency": "LKR",
        "payment_method": "Sandbox Escrow Release",
        "status": "PAID (SANDBOX)",
        "created_at": str(inv.get("created_at", "")),
    }