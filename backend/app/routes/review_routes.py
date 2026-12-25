"""
Review routes: submit a review after task completion.
Rules:
- Only one review per reviewer per task.
- Only the client and the assigned worker can review.
- Task must be COMPLETED.
- Cannot review yourself.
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
from app.database import reviews_collection, tasks_collection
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
from app.schemas.review_schema import ReviewCreateSchema
from app.utils.auth import get_current_user
from app.utils.helpers import (
    TASK_STATUS,
    create_notification,
    parse_object_id,
    refresh_worker_rating,
    serialize_review,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.post("/")
def submit_review(
    data: ReviewCreateSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.REVIEW_CREATE, resource_type=ResourceType.REVIEW)
    ),
):
    reviewer_id = str(current_user["_id"])

    if reviewer_id == data.reviewee_id:
        raise HTTPException(status_code=400, detail="You cannot review yourself")

    task = tasks_collection.find_one({"_id": parse_object_id(data.task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.get("status") != TASK_STATUS["COMPLETED"]:
        raise HTTPException(status_code=400, detail="Reviews can only be submitted after task completion")

    # Only the client and the assigned worker can review
    client_id = task.get("client_id", "")
    worker_id = task.get("assigned_worker_id", "")

    eligible_ids = frozenset(uid for uid in (client_id, worker_id) if uid)
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.REVIEW_CREATE,
        relationship=RelationshipPredicate.ELIGIBLE_REVIEWER,
        facts=ResourceFacts(
            resource_type=ResourceType.REVIEW,
            resource_id=data.task_id,
            owner_id=client_id,
            assigned_worker_id=worker_id,
            eligible_reviewer_ids=eligible_ids,
        ),
        request=request,
    )

    if data.reviewee_id not in (client_id, worker_id):
        raise HTTPException(status_code=400, detail="You can only review the other task participant")

    # One review per reviewer per task
    existing = reviews_collection.find_one({"task_id": data.task_id, "reviewer_id": reviewer_id})
    if existing:
        raise HTTPException(status_code=400, detail="You have already reviewed this task")

    reviewer_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    review_doc = {
        "task_id": data.task_id,
        "task_title": task.get("title", ""),
        "reviewer_id": reviewer_id,
        "reviewer_name": reviewer_name,
        "reviewee_id": data.reviewee_id,
        "rating": data.rating,
        "comment": data.comment or "",
        "created_at": datetime.utcnow(),
    }

    try:
        result = reviews_collection.insert_one(review_doc)
    except Exception:
        raise HTTPException(status_code=400, detail="You have already reviewed this task")

    review_doc["_id"] = result.inserted_id

    # Update worker's cached average rating
    if data.reviewee_id == worker_id:
        refresh_worker_rating(data.reviewee_id)

    create_notification(
        data.reviewee_id,
        f"{reviewer_name} left you a {data.rating}-star review.",
        "REVIEW",
    )

    return {"message": "Review submitted successfully", "review": serialize_review(review_doc)}


@router.get("/user/{user_id}")
def get_user_reviews(
    user_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
):
    skip = (page - 1) * limit
    total = reviews_collection.count_documents({"reviewee_id": user_id})
    reviews = [
        serialize_review(r)
        for r in reviews_collection.find({"reviewee_id": user_id})
        .sort("created_at", -1).skip(skip).limit(limit)
    ]

    # Calculate live average
    pipeline = [
        {"$match": {"reviewee_id": user_id}},
        {"$group": {"_id": None, "avg": {"$avg": "$rating"}, "count": {"$sum": 1}}},
    ]
    agg = list(reviews_collection.aggregate(pipeline))
    avg_rating = round(agg[0]["avg"], 2) if agg else 0.0
    review_count = agg[0]["count"] if agg else 0

    return {
        "reviews": reviews,
        "total": total,
        "average_rating": avg_rating,
        "review_count": review_count,
        "page": page,
        "limit": limit,
    }


@router.get("/task/{task_id}")
def get_task_reviews(
    task_id: str,
    _decision: PolicyDecision = Depends(
        require_permission(Permission.REVIEW_LIST, resource_type=ResourceType.REVIEW)
    ),
):
    reviews = [
        serialize_review(r)
        for r in reviews_collection.find({"task_id": task_id}).sort("created_at", -1)
    ]
    return reviews
