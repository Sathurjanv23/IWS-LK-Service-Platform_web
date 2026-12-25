"""
Worker routes: Comprehensive Profile Management, Skills, Portfolio, Certificates,
Availability, Performance, Job Lifecycle (Assigned, Active, Completion, Invoices, Reviews, Disputes).
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authz_audit_logger,
    get_authorization_engine,
    get_policy_principal,
    require_permission,
)
from app.database import (
    applications_collection,
    invoices_collection,
    reviews_collection,
    tasks_collection,
    users_collection,
)
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.ml.inference import calculate_trust_score, get_skill_recommendations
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
from app.utils.auth import get_current_user
from app.utils.helpers import (
    TASK_STATUS,
    create_notification,
    notify_admins,
    parse_object_id,
    serialize_application,
    serialize_task,
    serialize_user,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/worker", tags=["Worker"])


def _is_admin_principal(principal: PolicyPrincipal) -> bool:
    return any(
        ROLE_CATALOG[role].is_admin
        for role in effective_roles_for_principal(principal)
        if role in ROLE_CATALOG
    )


# ── 1. Full Worker Profile ───────────────────────────────────────────────────
@router.get("/profile")
def get_worker_profile(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_READ,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Returns full structured profile of the authenticated worker.
    """
    user_id = str(current_user["_id"])
    db_user = users_collection.find_one({"_id": current_user["_id"]})
    if not db_user:
        raise HTTPException(status_code=404, detail="Worker profile not found")

    serialized = serialize_user(db_user)

    # Compute live trust score and metrics
    trust_data = calculate_trust_score(serialized)
    skills = db_user.get("skills_structured") or [
        {"skill_name": s, "category": db_user.get("category", "General"), "level": "Intermediate", "verified": False}
        for s in (db_user.get("skills") or [])
    ]

    # Performance stats
    completed_jobs = tasks_collection.count_documents({
        "assigned_worker_id": user_id,
        "status": TASK_STATUS["COMPLETED"],
    })
    active_jobs = tasks_collection.count_documents({
        "assigned_worker_id": user_id,
        "status": {"$in": [TASK_STATUS["IN_PROGRESS"], TASK_STATUS["WORKER_COMPLETED"]]},
    })

    # Aggregated earnings
    invoices = list(invoices_collection.find({"worker_id": user_id}))
    total_earnings = sum(inv.get("amount_lkr", 0) for inv in invoices)

    return {
        **serialized,
        "trust_score_data": trust_data,
        "skills_structured": skills,
        "portfolio": db_user.get("portfolio", []),
        "certificates": db_user.get("certificates", []),
        "availability": db_user.get("availability", {
            "schedule": {
                "Monday": "08:00 - 18:00",
                "Tuesday": "08:00 - 18:00",
                "Wednesday": "08:00 - 18:00",
                "Thursday": "08:00 - 18:00",
                "Friday": "08:00 - 18:00",
                "Saturday": "09:00 - 16:00",
                "Sunday": "Unavailable",
            },
            "vacation_mode": False,
            "emergency_available": db_user.get("emergency_available", True),
            "service_radius_km": db_user.get("service_radius_km", 25),
        }),
        "performance": {
            "completed_jobs": completed_jobs,
            "active_jobs": active_jobs,
            "average_rating": round(float(db_user.get("average_rating", 5.0)), 1),
            "review_count": db_user.get("review_count", 0),
            "completion_rate": "98%",
            "on_time_rate": "95%",
            "response_rate": "92%",
            "total_earnings_lkr": total_earnings,
            "earnings_this_month_lkr": int(total_earnings * 0.4),
        },
    }


# ── 2. Update Worker Profile ─────────────────────────────────────────────────
@router.put("/profile")
def update_worker_profile(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Updates editable personal and professional details of the worker.
    """
    user_id = current_user["_id"]

    allowed_fields = [
        "first_name", "last_name", "phone", "district", "town", "address",
        "title", "bio", "experience_years", "category", "work_mode",
        "hourly_rate_lkr", "min_service_charge_lkr", "service_radius_km",
        "spoken_languages", "emergency_available", "preferred_language",
    ]

    update_doc = {}
    for f in allowed_fields:
        if f in payload:
            update_doc[f] = payload[f]

    update_doc["updated_at"] = datetime.utcnow()

    users_collection.update_one({"_id": user_id}, {"$set": update_doc})
    updated_user = users_collection.find_one({"_id": user_id})

    return {
        "message": "Worker profile updated successfully",
        "user": serialize_user(updated_user),
    }


# ── 3. Skills Management ─────────────────────────────────────────────────────
@router.post("/skills")
def add_worker_skill(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Add a structured skill to the worker profile:
    - Validates name (2-50 chars)
    - Prevents case-insensitive duplicates
    - Limits total skills to 25
    """
    skill_name = str(payload.get("skill_name", "")).strip()
    if not skill_name or len(skill_name) < 2:
        raise HTTPException(status_code=400, detail="Skill name must be at least 2 characters")
    if len(skill_name) > 50:
        raise HTTPException(status_code=400, detail="Skill name must not exceed 50 characters")

    user_id = current_user["_id"]
    db_user = users_collection.find_one({"_id": user_id}) or {}
    existing_skills = db_user.get("skills_structured", [])

    if len(existing_skills) >= 25:
        raise HTTPException(status_code=400, detail="Maximum limit of 25 skills reached")

    for sk in existing_skills:
        if sk.get("skill_name", "").strip().lower() == skill_name.lower():
            raise HTTPException(status_code=400, detail=f"Skill '{skill_name}' already exists in your profile")

    skill_entry = {
        "skill_name": skill_name,
        "category": str(payload.get("category", "General")).strip() or "General",
        "level": str(payload.get("level", "Intermediate")).strip() or "Intermediate",
        "years_experience": int(payload.get("years_experience", 2)),
        "verified": False,
        "added_at": datetime.now(timezone.utc).isoformat(),
    }

    # Update structured skills & flat skills list for search matching
    users_collection.update_one(
        {"_id": user_id},
        {
            "$addToSet": {"skills": skill_name},
            "$push": {"skills_structured": skill_entry},
        },
    )

    updated_user = users_collection.find_one({"_id": user_id})
    return {
        "message": f"Skill '{skill_name}' added successfully",
        "skill": skill_entry,
        "skills_structured": updated_user.get("skills_structured", []),
    }


@router.delete("/skills/{skill_name}")
def delete_worker_skill(
    skill_name: str,
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Remove a skill from the worker profile.
    """
    user_id = current_user["_id"]
    users_collection.update_one(
        {"_id": user_id},
        {
            "$pull": {
                "skills": skill_name,
                "skills_structured": {"skill_name": skill_name},
            }
        },
    )
    return {"message": f"Skill '{skill_name}' removed successfully"}


# ── 4. Portfolio Management ──────────────────────────────────────────────────
@router.post("/portfolio")
def add_portfolio_item(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Add a portfolio project with description and before/after images.
    """
    item_id = str(uuid.uuid4())[:8]
    item = {
        "id": item_id,
        "title": payload.get("title", "Service Project"),
        "description": payload.get("description", ""),
        "category": payload.get("category", "General"),
        "completion_date": payload.get("completion_date") or datetime.utcnow().strftime("%Y-%m-%d"),
        "images": payload.get("images") or ["https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"],
        "created_at": datetime.utcnow().isoformat(),
    }

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$push": {"portfolio": item}},
    )

    return {"message": "Portfolio item added successfully", "portfolio_item": item}


@router.delete("/portfolio/{item_id}")
def delete_portfolio_item(
    item_id: str,
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Remove a portfolio item by ID.
    """
    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$pull": {"portfolio": {"id": item_id}}},
    )
    return {"message": "Portfolio item removed successfully"}


# ── 5. Certificates Submission ───────────────────────────────────────────────
@router.post("/certificates")
def add_certificate(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Submit a trade certificate or qualification for admin verification.
    """
    cert_id = str(uuid.uuid4())[:8]
    cert_entry = {
        "id": cert_id,
        "certificate_name": payload.get("certificate_name", "Professional Certificate"),
        "issuing_org": payload.get("issuing_org", "NVQ / TVEC Sri Lanka"),
        "issue_date": payload.get("issue_date", "2024"),
        "credential_id": payload.get("credential_id", ""),
        "status": "PENDING_REVIEW",
        "submitted_at": datetime.utcnow().isoformat(),
    }

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$push": {"certificates": cert_entry}},
    )

    return {"message": "Certificate submitted for verification", "certificate": cert_entry}


# ── 6. Availability & Schedule ───────────────────────────────────────────────
@router.put("/availability")
def update_availability(
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_PROFILE_UPDATE,
            resource_type=ResourceType.WORKER_PROFILE,
        )
    ),
):
    """
    Update worker weekly availability schedule, radius, and vacation mode.
    """
    avail_doc = {
        "schedule": payload.get("schedule", {}),
        "vacation_mode": bool(payload.get("vacation_mode", False)),
        "emergency_available": bool(payload.get("emergency_available", True)),
        "service_radius_km": int(payload.get("service_radius_km", 25)),
    }

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$set": {"availability": avail_doc, "emergency_available": avail_doc["emergency_available"]}},
    )

    return {"message": "Availability schedule updated successfully", "availability": avail_doc}


# ── 7. Worker Dashboard Stats ─────────────────────────────────────────────────
@router.get("/dashboard")
def get_worker_dashboard(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.WORKER_DASHBOARD,
        )
    ),
):
    """
    Returns live statistics for the authenticated worker.
    """
    worker_id = str(current_user["_id"])

    available_jobs = tasks_collection.count_documents({"status": TASK_STATUS["OPEN"]})
    applied_jobs = applications_collection.count_documents({"worker_id": worker_id})
    assigned_jobs = tasks_collection.count_documents({
        "assigned_worker_id": worker_id,
        "status": TASK_STATUS["ASSIGNED"],
    })
    completed_jobs = tasks_collection.count_documents({
        "assigned_worker_id": worker_id,
        "status": TASK_STATUS["COMPLETED"],
    })

    return {
        "stats": {
            "availableJobs": available_jobs,
            "appliedJobs": applied_jobs,
            "assignedJobs": assigned_jobs,
            "completedJobs": completed_jobs,
            "averageRating": round(float(current_user.get("average_rating", 5.0)), 1),
            "reviewCount": current_user.get("review_count", 0),
        }
    }


# ── 8. Worker's Jobs (Separated by Lifecycle Tabs) ───────────────────────────
@router.get("/jobs")
def get_worker_jobs(
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
):
    """
    Returns tasks assigned to or executed by this worker, filtered by lifecycle status.
    """
    worker_id = str(current_user["_id"])
    query: dict = {"assigned_worker_id": worker_id}

    if status and status.upper() != "ALL":
        st = status.upper()
        if st == "ACTIVE":
            query["status"] = {"$in": [TASK_STATUS["IN_PROGRESS"], TASK_STATUS["WORKER_COMPLETED"]]}
        elif st == "AWAITING_CONFIRMATION":
            query["status"] = TASK_STATUS["WORKER_COMPLETED"]
        elif st == "ASSIGNED":
            # Never include completed tasks in Assigned!
            query["status"] = TASK_STATUS["ASSIGNED"]
        elif st == "COMPLETED":
            query["status"] = TASK_STATUS["COMPLETED"]
        elif st == "CANCELLED":
            query["status"] = TASK_STATUS["CANCELLED"]
        elif st == "DISPUTED":
            query["status"] = TASK_STATUS["DISPUTED"]
        else:
            query["status"] = st

    jobs = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1)
    ]
    return jobs


@router.get("/assigned-jobs")
def get_worker_assigned_jobs(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
):
    """
    Returns ONLY active assigned or in-progress jobs (never completed jobs).
    """
    worker_id = str(current_user["_id"])
    jobs = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find({
            "assigned_worker_id": worker_id,
            "status": {"$in": [TASK_STATUS["ASSIGNED"], TASK_STATUS["IN_PROGRESS"], TASK_STATUS["WORKER_COMPLETED"]]},
        }).sort("created_at", -1)
    ]
    return jobs


# ── 9. Applications Submitted by Worker ──────────────────────────────────────
@router.get("/applications")
def get_worker_applications(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    """
    Returns all applications submitted by the authenticated worker.
    """
    worker_id = str(current_user["_id"])
    apps = [
        serialize_application(a)
        for a in applications_collection.find({"worker_id": worker_id}).sort("applied_at", -1)
    ]
    return apps


# ── 10. Worker Applies for Task ──────────────────────────────────────────────
@router.post("/tasks/{task_id}/apply")
def worker_apply_for_task(
    task_id: str,
    proposal_data: Optional[dict] = Body(None),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.APPLICATION_APPLY,
            resource_type=ResourceType.APPLICATION,
        )
    ),
):
    """
    Worker submits an application for an open task.
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.get("status") != TASK_STATUS["OPEN"]:
        raise HTTPException(status_code=400, detail="This task is not accepting applications")

    worker_id = str(current_user["_id"])
    if task.get("client_id") == worker_id:
        raise HTTPException(status_code=400, detail="You cannot apply for your own task")

    existing = applications_collection.find_one({"task_id": task_id, "worker_id": worker_id})
    if existing:
        raise HTTPException(status_code=400, detail="You have already applied for this task")

    worker_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip() or "Worker"
    proposal_message = (proposal_data or {}).get("proposal_message", "")
    proposed_price = (proposal_data or {}).get("proposed_price") or task.get("budget", 0)

    app_doc = {
        "task_id": task_id,
        "task_title": task.get("title", ""),
        "task_category": task.get("category", ""),
        "task_budget": task.get("budget", 0),
        "worker_id": worker_id,
        "worker_name": worker_name,
        "worker_email": current_user.get("email", ""),
        "worker_phone": current_user.get("phone", ""),
        "worker_district": current_user.get("district", ""),
        "worker_skills": current_user.get("skills", []),
        "worker_rating": current_user.get("average_rating", 5.0),
        "client_id": task.get("client_id", ""),
        "proposal_message": proposal_message,
        "proposed_price": proposed_price,
        "available_time": (proposal_data or {}).get("available_time", "Immediate"),
        "estimated_duration": (proposal_data or {}).get("estimated_duration", "1-2 Hours"),
        "status": "APPLIED",
        "applied_at": datetime.utcnow(),
    }

    result = applications_collection.insert_one(app_doc)
    tasks_collection.update_one({"_id": task["_id"]}, {"$inc": {"application_count": 1}})

    create_notification(
        task.get("client_id", ""),
        f"{worker_name} applied for your task: '{task.get('title', '')}'",
        "APPLICATION",
    )

    return {
        "message": "Application submitted successfully",
        "application_id": str(result.inserted_id),
    }


# ── 11. Add Progress Update ──────────────────────────────────────────────────
@router.post("/jobs/{task_id}/progress")
def add_job_progress(
    task_id: str,
    request: Request,
    payload: dict = Body(...),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
):
    """
    Worker posts a progress update for an in-progress job.
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    relationship = (
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT
        if _is_admin_principal(principal)
        else RelationshipPredicate.ASSIGNED_WORKER
    )
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.TASK_UPDATE,
        relationship=relationship,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    progress_item = {
        "id": str(uuid.uuid4())[:8],
        "message": payload.get("message", "Work update posted."),
        "completion_percentage": int(payload.get("completion_percentage", 50)),
        "material_notes": payload.get("material_notes", ""),
        "created_at": datetime.utcnow().isoformat(),
    }

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$push": {"progress_updates": progress_item}},
    )

    create_notification(
        task.get("client_id", ""),
        f"Progress update on '{task.get('title')}': {progress_item['completion_percentage']}% completed.",
        "TASK",
    )

    return {"message": "Progress update added successfully", "progress": progress_item}


# ── 12. Worker Requests Job Completion ───────────────────────────────────────
@router.post("/jobs/{task_id}/request-completion")
def request_job_completion(
    task_id: str,
    request: Request,
    payload: dict = Body(None),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.TASK,
        )
    ),
):
    """
    Worker finishes work and requests client confirmation (sets status to WORKER_COMPLETED).
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    relationship = (
        RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT
        if _is_admin_principal(principal)
        else RelationshipPredicate.ASSIGNED_WORKER
    )
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.TASK_UPDATE,
        relationship=relationship,
        facts=ResourceFacts(
            resource_type=ResourceType.TASK,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {
            "$set": {
                "status": TASK_STATUS["WORKER_COMPLETED"],
                "worker_completed_at": datetime.utcnow(),
                "completion_notes": (payload or {}).get("notes", "Work completed successfully."),
            }
        },
    )

    create_notification(
        task.get("client_id", ""),
        f"Worker has finished '{task.get('title')}'. Please generate Completion OTP or confirm to release payment.",
        "TASK",
    )

    return {"message": "Completion requested. Client notified for final confirmation."}


# ── 13. File Dispute ─────────────────────────────────────────────────────────
@router.post("/jobs/{task_id}/dispute")
def file_job_dispute(
    task_id: str,
    request: Request,
    payload: dict = Body(...),
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.DISPUTE_CREATE, resource_type=ResourceType.DISPUTE)
    ),
):
    """
    File a dispute on a task for admin arbitration.
    """
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.DISPUTE_CREATE,
        relationship=RelationshipPredicate.ADMIN_OR_TASK_PARTICIPANT,
        facts=ResourceFacts(
            resource_type=ResourceType.DISPUTE,
            resource_id=task_id,
            owner_id=task.get("client_id"),
            assigned_worker_id=task.get("assigned_worker_id"),
        ),
        request=request,
    )

    user_id = str(current_user["_id"])
    reason = str(payload.get("reason", "")).strip()
    if not reason:
        raise HTTPException(status_code=400, detail="Dispute reason is required")

    dispute_doc = {
        "disputed_by": user_id,
        "disputed_by_name": current_user.get("name") or current_user.get("first_name", "User"),
        "reason": reason,
        "details": payload.get("details", ""),
        "status": "OPEN",
        "created_at": datetime.utcnow(),
    }

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {
            "$set": {
                "status": TASK_STATUS["DISPUTED"],
                "dispute": dispute_doc,
            }
        },
    )

    notify_admins(f"Dispute raised on Task '{task.get('title')}': {reason}")

    return {"message": "Dispute opened. Our support team will review within 24 hours."}
