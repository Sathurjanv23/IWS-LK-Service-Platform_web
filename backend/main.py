"""
IWS.LK Backend — Application Entry Point

Creates the FastAPI application via the enterprise composition root (app/bootstrap/)
while preserving all module-level symbols expected by Uvicorn and tests.
"""

import logging
import os
import re
import sys

from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse

# ── Fail fast on bad configuration before importing anything else ─────────────
try:
    from app.config import settings
except ValueError as exc:
    print(f"\n[STARTUP ERROR] {exc}\n", file=sys.stderr)
    sys.exit(1)

from app.bootstrap.app_factory import create_app
from app.database import db, tasks_collection
from app.utils.auth import get_current_user

logging.basicConfig(
    level=getattr(logging, settings.logging.level, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

app = create_app(settings)

# ── Authenticated File Serving (SEC-002) ──────────────────────────────────────
UPLOAD_DIR = settings.storage.upload_dir
PROFILE_PHOTO_DIR = os.path.join(UPLOAD_DIR, "profile-photos")
PRIVATE_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "private")
os.makedirs(PROFILE_PHOTO_DIR, exist_ok=True)
os.makedirs(PRIVATE_UPLOAD_DIR, exist_ok=True)

_SAFE_PHOTO_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}\.(webp|jpg|jpeg|png)$")
_SAFE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _resolve_confined_file(base_dir: str, filename: str) -> str:
    """Resolve a filename safely inside base_dir, rejecting traversal and symlinks."""
    safe_name = os.path.basename(filename)
    if safe_name != filename or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    candidate = os.path.join(base_dir, safe_name)
    if os.path.islink(candidate):
        raise HTTPException(status_code=403, detail="Symbolic links are not permitted")
    file_path = os.path.realpath(candidate)
    real_base = os.path.realpath(base_dir)
    if not file_path.startswith(real_base + os.sep):
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return file_path


@app.get("/uploads/profile-photos/{filename}", tags=["Files"])
def get_profile_photo(filename: str, current_user: dict = Depends(get_current_user)):
    """Serve profile photos only to authenticated users with strict path/symlink protection."""
    if not _SAFE_PHOTO_NAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid file identifier")
    file_path = _resolve_confined_file(PROFILE_PHOTO_DIR, filename)
    return FileResponse(
        file_path,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
            "Content-Disposition": "inline",
        },
    )


@app.get("/uploads/private/{file_id}", tags=["Files"])
def get_private_file(file_id: str, current_user: dict = Depends(get_current_user)):
    """Serve private files with resource-level authorization (owner, admin, or task participant)."""
    if not _SAFE_FILE_ID_RE.match(file_id):
        raise HTTPException(status_code=400, detail="Invalid file identifier")

    record = db["files"].find_one({"file_id": file_id})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    user_id = str(current_user.get("_id", ""))
    user_role = str(current_user.get("role", "")).upper()
    is_admin = user_role in ("ADMIN", "SUPER_ADMIN")
    is_owner = record.get("owner_id") == user_id

    is_task_participant = False
    task_id = record.get("task_id")
    if task_id and not (is_admin or is_owner):
        from bson import ObjectId
        from bson.errors import InvalidId
        try:
            task = tasks_collection.find_one({"_id": ObjectId(task_id)})
        except InvalidId:
            task = None
        if task:
            is_task_participant = user_id in (
                str(task.get("client_id", "")),
                str(task.get("assigned_worker_id", "")),
            )

    if not (is_admin or is_owner or is_task_participant):
        raise HTTPException(status_code=403, detail="Access denied")

    storage_name = record.get("storage_name", "")
    file_path = _resolve_confined_file(PRIVATE_UPLOAD_DIR, storage_name)
    return FileResponse(
        file_path,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="{os.path.basename(record.get("original_name", storage_name))}"',
        },
    )


@app.get("/", tags=["Health"])
def root():
    return {"message": "IWS.LK backend running", "version": "2.0.0"}


@app.get("/health", tags=["Health"])
def health():
    """Liveness probe — returns 200 if the process is alive."""
    return {"status": "healthy", "version": "2.0.0"}
