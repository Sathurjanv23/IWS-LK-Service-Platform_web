"""
User profile routes: view and update profile, change password, assigned jobs for workers.
"""

import logging
from datetime import datetime, timezone

from app.api.standards import ChangePasswordResponse
from app.database import applications_collection, tasks_collection, users_collection
from app.routes.auth_routes import perform_change_password
from app.schemas.user_schema import ChangePasswordSchema, UpdateProfileSchema
from app.bootstrap.authz_providers import get_policy_principal, require_permission
from app.modules.authorization import (
    ROLE_CATALOG,
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    ResourceType,
    effective_roles_for_principal,
)
from app.utils.auth import get_current_user
from app.utils.helpers import serialize_task, serialize_user
from fastapi import APIRouter, Depends, HTTPException, Request, Response

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user", tags=["User Profile"])


@router.get("/profile")
def get_profile(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.PROFILE_READ, resource_type=ResourceType.PROFILE)
    ),
):
    return serialize_user(current_user)


@router.put("/profile")
def update_profile(
    data: UpdateProfileSchema,
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.PROFILE_UPDATE, resource_type=ResourceType.PROFILE)
    ),
):
    update_data = {}
    for field, value in data.model_dump().items():
        if value is not None:
            if isinstance(value, str):
                update_data[field] = value.strip()
            else:
                update_data[field] = value

    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")

    users_collection.update_one({"_id": current_user["_id"]}, {"$set": update_data})
    updated = users_collection.find_one({"_id": current_user["_id"]})
    return {"message": "Profile updated successfully", "user": serialize_user(updated)}


# ── Profile Photo Upload & Remove ──────────────────────────────────────────────
import os
import io
import uuid
from fastapi import UploadFile, File
from PIL import Image

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads", "profile-photos")
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_PHOTO_TYPES = ("image/jpeg", "image/png", "image/webp")
ALLOWED_PHOTO_FORMATS = ("JPEG", "PNG", "WEBP")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _delete_old_profile_photo(avatar_url: str) -> None:
    """Safely remove a previous local profile photo within UPLOAD_DIR."""
    if not avatar_url or "/uploads/profile-photos/" not in avatar_url:
        return
    old_filename = os.path.basename(avatar_url.split("/uploads/profile-photos/")[-1])
    old_path = os.path.realpath(os.path.join(UPLOAD_DIR, old_filename))
    real_upload_dir = os.path.realpath(UPLOAD_DIR)
    if old_path.startswith(real_upload_dir + os.sep) and os.path.isfile(old_path):
        try:
            os.remove(old_path)
        except OSError as exc:
            logger.warning("Failed to remove old profile photo %s: %s", old_filename, exc)


@router.post("/profile-photo")
async def upload_profile_photo(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.PROFILE_PHOTO_MANAGE,
            resource_type=ResourceType.PROFILE,
        )
    ),
):
    """
    Secure profile photo upload:
    - Validates MIME type and max size (5 MB)
    - Validates image stream via Pillow
    - Strips EXIF metadata and resizes if needed
    - Saves unique webp file and updates user avatar_url
    """
    if file.content_type not in ALLOWED_PHOTO_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported image format. Please upload a JPEG, PNG, or WebP file."
        )

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds maximum limit of 5 MB."
        )

    try:
        image = Image.open(io.BytesIO(contents), formats=ALLOWED_PHOTO_FORMATS)
        detected_format = image.format
        image.verify()  # verify integrity
        if detected_format not in ALLOWED_PHOTO_FORMATS:
            raise HTTPException(
                status_code=400,
                detail="Corrupted or invalid image file.",
            )
        # Reopen for transformation
        image = Image.open(io.BytesIO(contents), formats=ALLOWED_PHOTO_FORMATS)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Corrupted or invalid image file."
        )

    # Convert to RGB if RGBA/P
    if image.mode in ("RGBA", "P"):
        image = image.convert("RGB")

    # Resize if excessively large
    max_dim = 1200
    if image.width > max_dim or image.height > max_dim:
        image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    # Generate unique filename
    filename = f"{uuid.uuid4().hex}.webp"
    filepath = os.path.join(UPLOAD_DIR, filename)

    # Save optimized image
    image.save(filepath, format="WEBP", quality=85, optimize=True)

    # Clean up old custom local photo if present
    _delete_old_profile_photo(current_user.get("avatar_url", ""))

    avatar_url = f"http://127.0.0.1:8000/uploads/profile-photos/{filename}"
    now = datetime.now(timezone.utc)

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {
            "$set": {
                "avatar_url": avatar_url,
                "profile_photo_url": avatar_url,
                "profile_photo_updated_at": now,
                "updated_at": now,
            }
        },
    )

    return {
        "message": "Profile photo updated successfully",
        "avatar_url": avatar_url,
    }


@router.delete("/profile-photo")
def remove_profile_photo(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.PROFILE_PHOTO_MANAGE,
            resource_type=ResourceType.PROFILE,
        )
    ),
):
    """
    Removes custom uploaded profile photo.
    """
    _delete_old_profile_photo(current_user.get("avatar_url", ""))

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {
            "$unset": {
                "avatar_url": "",
                "profile_photo_url": "",
            },
            "$set": {
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    return {
        "message": "Profile photo removed successfully",
        "avatar_url": None,
    }


@router.put("/change-password", response_model=ChangePasswordResponse)
def change_password(
    data: ChangePasswordSchema,
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(Permission.PROFILE_UPDATE, resource_type=ResourceType.PROFILE)
    ),
):
    return perform_change_password(
        data=data,
        request=request,
        response=response,
        current_user=current_user,
    )


@router.get("/assigned-jobs")
def get_assigned_jobs(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.WORKER_DASHBOARD,
        )
    ),
    page: int = 1,
    limit: int = 20,
):
    worker_id = str(current_user["_id"])
    query = {"assigned_worker_id": worker_id}
    skip = (page - 1) * limit
    total = tasks_collection.count_documents(query)
    jobs = [
        serialize_task(t, include_private=True)
        for t in tasks_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]
    return {"jobs": jobs, "total": total, "page": page, "limit": limit}


@router.get("/dashboard/worker")
def worker_dashboard(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.WORKER_DASHBOARD_READ,
            resource_type=ResourceType.WORKER_DASHBOARD,
        )
    ),
):
    worker_id = str(current_user["_id"])
    return {
        "stats": {
            "availableJobs": tasks_collection.count_documents({"status": "OPEN"}),
            "appliedJobs": applications_collection.count_documents({"worker_id": worker_id}),
            "assignedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id, "status": "ASSIGNED"
            }),
            "completedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id, "status": "COMPLETED"
            }),
            "averageRating": current_user.get("average_rating", 0.0),
            "reviewCount": current_user.get("review_count", 0),
        }
    }


@router.get("/dashboard/client")
def client_dashboard(
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.CLIENT_DASHBOARD_READ,
            resource_type=ResourceType.CLIENT_DASHBOARD,
        )
    ),
):
    client_id = str(current_user["_id"])
    is_admin_actor = any(
        ROLE_CATALOG[r].is_admin
        for r in effective_roles_for_principal(principal)
        if r in ROLE_CATALOG
    )
    query = {} if is_admin_actor else {"client_id": client_id}

    return {
        "stats": {
            "tasksPosted": tasks_collection.count_documents(query),
            "openTasks": tasks_collection.count_documents({**query, "status": "OPEN"}),
            "assignedTasks": tasks_collection.count_documents({**query, "status": "ASSIGNED"}),
            "workerCompletedTasks": tasks_collection.count_documents({**query, "status": "WORKER_COMPLETED"}),
            "completedTasks": tasks_collection.count_documents({**query, "status": "COMPLETED"}),
            "pendingApplications": applications_collection.count_documents(
                {"client_id": client_id, "status": "APPLIED"} if not is_admin_actor else {"status": "APPLIED"}
            ),
        }
    }