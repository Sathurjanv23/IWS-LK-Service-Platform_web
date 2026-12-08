"""
IWS.LK Backend — Application Entry Point

This file creates the FastAPI app, registers middleware, includes routers,
and adds the /health and /ready endpoints.

All business logic lives in app/routes/. This file contains NO route handlers.
"""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# ── Fail fast on bad configuration before importing anything else ─────────────
try:
    from app.config import settings
except ValueError as exc:
    print(f"\n[STARTUP ERROR] {exc}\n", file=sys.stderr)
    sys.exit(1)

# ── Database ──────────────────────────────────────────────────────────────────
from app.database import create_indexes, db_manager

# ── Routers ───────────────────────────────────────────────────────────────────
from app.routes.auth_routes         import router as auth_router
from app.routes.task_routes         import router as task_router
from app.routes.application_routes  import router as application_router
from app.routes.notification_routes import router as notification_router
from app.routes.chat_routes         import router as chat_router
from app.routes.review_routes       import router as review_router
from app.routes.user_routes         import router as user_router
from app.routes.admin_routes        import router as admin_router
from app.routes.recommendation_routes import router as recommendation_router
from app.routes.client_routes       import router as client_router
from app.routes.worker_routes       import router as worker_router
from app.routes.ai_routes           import router as ai_router
from app.ml.inference               import load_models

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting IWS.LK backend…")
    db_manager.connect()
    create_indexes()
    logger.info("MongoDB indexes created/verified.")
    load_models()
    logger.info("AI & ML models loaded into memory.")
    yield
    db_manager.close()
    logger.info("IWS.LK backend shut down cleanly.")


# ── Application ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="IWS.LK Service Platform API",
    description=(
        "Full-stack service marketplace for Sri Lanka. "
        "Connects Clients, Workers, and Admins with task management, "
        "real-time chat, notifications, and AI-powered job recommendations."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "Accept-Language",
        "Origin",
        "X-Requested-With",
    ],
)

# ── Authenticated File Serving (SEC-002) ──────────────────────────────────────
import os
import re
from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse
from app.database import db, tasks_collection
from app.utils.auth import get_current_user

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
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
    """
    Serve private user-owned, job-related, verification, or identity files
    with resource-level authorization (owner, admin, or task participant).
    """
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

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(client_router)
app.include_router(worker_router)
app.include_router(ai_router)
app.include_router(task_router)
app.include_router(application_router)
app.include_router(notification_router)
app.include_router(chat_router)
app.include_router(review_router)
app.include_router(user_router)
app.include_router(admin_router)
app.include_router(recommendation_router)


# ── Health endpoints ──────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"message": "IWS.LK backend running", "version": "2.0.0"}


@app.get("/health", tags=["Health"])
def health():
    """Liveness probe — returns 200 if the process is alive."""
    return {"status": "healthy", "version": "2.0.0"}


@app.get("/ready", tags=["Health"])
def ready():
    """Readiness probe — checks MongoDB connectivity."""
    from app.database import db
    try:
        db.command("ping")
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        from fastapi import HTTPException
        logger.error("Database not ready: %s", exc)
        raise HTTPException(status_code=503, detail="Database unavailable")