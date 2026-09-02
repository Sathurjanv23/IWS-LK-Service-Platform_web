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
from app.database import create_indexes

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
    create_indexes()
    logger.info("MongoDB indexes created/verified.")
    load_models()
    logger.info("AI & ML models loaded into memory.")
    yield
    logger.info("IWS.LK backend shutting down.")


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
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static Uploads ────────────────────────────────────────────────────────────
import os
from fastapi.staticfiles import StaticFiles

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
PROFILE_PHOTO_DIR = os.path.join(UPLOAD_DIR, "profile-photos")
os.makedirs(PROFILE_PHOTO_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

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