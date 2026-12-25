"""
Recommendation endpoint: GET /recommendations/jobs
Returns personalised job recommendations for authenticated workers.
"""

import logging
from fastapi import APIRouter, Depends, Query

from app.bootstrap.authz_providers import require_permission
from app.database import applications_collection
from app.database import tasks_collection as tc
from app.modules.authorization import Permission, PolicyDecision, ResourceType
from app.services.recommendation_service import get_recommendations
from app.utils.auth import get_current_user
from app.utils.helpers import TASK_STATUS, serialize_task

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.get("/jobs")
def get_job_recommendations(
    current_user: dict = Depends(get_current_user),
    _worker_cap: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
    _rec_cap: PolicyDecision = Depends(
        require_permission(
            Permission.RECOMMENDATION_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
    top_n: int = Query(20, ge=1, le=50),
):
    """
    Returns personalised job recommendations for the authenticated worker.

    Response shape per recommendation:
      - task: serialised task object
      - match_percent: 0-100 integer
      - explanation: string describing why this task was recommended

    Algorithm: content-based TF-IDF + cosine similarity.
    This is NOT supervised ML — see recommendation_service.py for documentation.
    Cold-start fallback is active when the worker has no profile data.
    """
    worker_id = str(current_user["_id"])

    # Fetch tasks the worker has already applied for (exclude from recommendations)
    applied_task_ids = set(
        a.get("task_id")
        for a in applications_collection.find({"worker_id": worker_id}, {"task_id": 1})
    )

    # Get all OPEN tasks not already applied for
    open_tasks_raw = list(
        tc.find({"status": TASK_STATUS["OPEN"], "_id": {"$nin": []}})
        .sort("created_at", -1)
        .limit(200)
    )

    # Filter out already-applied tasks
    open_tasks_raw = [
        t for t in open_tasks_raw if str(t["_id"]) not in applied_task_ids
    ]

    # Serialise tasks for the service
    open_tasks = [serialize_task(t, include_private=False) for t in open_tasks_raw]

    # Fetch worker's completed job categories for history signal
    completed_tasks = list(
        tc.find({"assigned_worker_id": worker_id, "status": TASK_STATUS["COMPLETED"]}, {"category": 1})
    )
    completed_categories = [t.get("category", "") for t in completed_tasks if t.get("category")]

    # Run recommendation engine
    recommendations = get_recommendations(
        worker=current_user,
        open_tasks=open_tasks,
        completed_categories=completed_categories,
        top_n=top_n,
    )

    return {
        "recommendations": recommendations,
        "total": len(recommendations),
        "algorithm": "content-based-tfidf-cosine",
        "note": (
            "Recommendations are based on your skills, preferred categories, district, "
            "and job history. This is a content-based ranking system."
        ),
    }


@router.get("/top-workers")
def get_top_workers(
    limit: int = Query(10, ge=1, le=20),
    _client_cap: PolicyDecision = Depends(
        require_permission(
            Permission.CLIENT_DASHBOARD_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
    _rec_cap: PolicyDecision = Depends(
        require_permission(
            Permission.RECOMMENDATION_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
):
    """Return top-rated workers based on real reviews and completed jobs."""
    from app.database import users_collection
    from app.utils.helpers import serialize_user

    workers = [
        serialize_user(w)
        for w in users_collection.find({"role": "WORKER", "status": "Active"})
        .sort([("average_rating", -1), ("review_count", -1)])
        .limit(limit)
    ]
    return workers
