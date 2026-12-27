"""FastAPI Application Factory for explicit lifecycle and isolated testing."""

import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.correlation import CorrelationMiddleware
from app.api.middleware.csrf import CSRF_HEADER_NAME, CsrfProtectionMiddleware
from app.api.middleware.exceptions import register_exception_handlers
from app.api.middleware.security_headers import SecurityHeadersMiddleware
from app.api.v1 import v1_router
from app.config import settings as default_settings
from app.core.settings import EnterpriseSettings
from app.database import create_indexes
from app.database import db_manager as default_db_manager
from app.infrastructure.database.mongo import MongoDatabaseManager
from app.infrastructure.observability.health import health_router
from app.ml.inference import load_models
from app.routes.admin_routes import router as admin_router
from app.routes.ai_routes import router as ai_router
from app.routes.application_routes import router as application_router
from app.routes.auth_routes import router as auth_router
from app.routes.chat_routes import router as chat_router
from app.routes.client_routes import router as client_router
from app.routes.notification_routes import router as notification_router
from app.routes.organization_routes import router as organization_router
from app.routes.recommendation_routes import router as recommendation_router
from app.routes.review_routes import router as review_router
from app.routes.task_routes import router as task_router
from app.routes.user_routes import router as user_router
from app.routes.worker_routes import router as worker_router

logger = logging.getLogger(__name__)


def create_app(
    custom_settings: Optional[EnterpriseSettings] = None,
    custom_db_manager: Optional[MongoDatabaseManager] = None,
    *,
    init_db_on_startup: bool = True,
) -> FastAPI:
    cfg = custom_settings or default_settings
    mgr = custom_db_manager or default_db_manager

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Starting IWS.LK backend (env=%s)…", cfg.APP_ENV.value)
        if init_db_on_startup:
            mgr.connect()
            if custom_db_manager is None:
                create_indexes()
        load_models()
        yield
        mgr.close()
        logger.info("IWS.LK backend shut down cleanly.")

    application = FastAPI(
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

    application.state.settings = cfg
    application.state.db_manager = mgr
    application.add_middleware(CsrfProtectionMiddleware)
    application.add_middleware(CorrelationMiddleware)
    application.add_middleware(SecurityHeadersMiddleware)
    register_exception_handlers(application)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "Accept-Language",
            "Origin",
            "X-Requested-With",
            "X-Organization-Id",
            "X-Support-Reason",
            CSRF_HEADER_NAME,
        ],
    )

    for router in (
        auth_router,
        client_router,
        worker_router,
        ai_router,
        task_router,
        application_router,
        notification_router,
        chat_router,
        review_router,
        user_router,
        admin_router,
        organization_router,
        recommendation_router,
    ):
        application.include_router(router)

    application.include_router(health_router)
    application.include_router(v1_router)

    os.makedirs(os.path.join(cfg.storage.upload_dir, "profile-photos"), exist_ok=True)
    os.makedirs(os.path.join(cfg.storage.upload_dir, "private"), exist_ok=True)
    return application
