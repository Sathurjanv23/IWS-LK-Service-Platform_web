"""Centralized FastAPI dependency injection providers (Composition Root)."""

from fastapi import Depends
from pymongo.database import Database

from app.config import settings
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.repositories import (
    MongoApplicationRepository,
    MongoReviewRepository,
    MongoSessionRepository,
    MongoTaskRepository,
    MongoUserRepository,
)
from app.modules.identity.application import IdentityProfileService
from app.modules.identity.session_service import (
    SessionLifecycleService,
    SessionPolicyConfig,
    SessionRevocationService,
)
from app.modules.jobs.application import TaskApplicationService
from app.shared.clock import Clock, UtcClock
from app.shared.context import ActorContext
from app.utils.auth import get_current_user


def get_settings() -> EnterpriseSettings:
    return settings


def get_clock() -> Clock:
    return UtcClock()


def get_user_repository(db: Database = Depends(get_db)) -> MongoUserRepository:
    return MongoUserRepository(db)


def get_session_repository(db: Database = Depends(get_db)) -> MongoSessionRepository:
    return MongoSessionRepository(db)


def get_task_repository(db: Database = Depends(get_db)) -> MongoTaskRepository:
    return MongoTaskRepository(db)


def get_application_repository(db: Database = Depends(get_db)) -> MongoApplicationRepository:
    return MongoApplicationRepository(db)


def get_review_repository(db: Database = Depends(get_db)) -> MongoReviewRepository:
    return MongoReviewRepository(db)


def get_identity_profile_service(
    user_repo: MongoUserRepository = Depends(get_user_repository),
) -> IdentityProfileService:
    return IdentityProfileService(user_repo)


def get_session_policy_config(
    cfg: EnterpriseSettings = Depends(get_settings),
) -> SessionPolicyConfig:
    return SessionPolicyConfig(
        hmac_key=cfg.SESSION_HMAC_KEY,
        refresh_ttl_days=cfg.REFRESH_TOKEN_EXPIRE_DAYS,
        grace_seconds=cfg.SESSION_ROTATION_GRACE_SECONDS,
    )


def get_session_lifecycle_service(
    session_repo: MongoSessionRepository = Depends(get_session_repository),
    policy: SessionPolicyConfig = Depends(get_session_policy_config),
) -> SessionLifecycleService:
    return SessionLifecycleService(session_repo, policy)


def get_session_revocation_service(
    session_repo: MongoSessionRepository = Depends(get_session_repository),
    user_repo: MongoUserRepository = Depends(get_user_repository),
) -> SessionRevocationService:
    return SessionRevocationService(session_repo, user_repo)


def get_task_application_service(
    task_repo: MongoTaskRepository = Depends(get_task_repository),
    app_repo: MongoApplicationRepository = Depends(get_application_repository),
    clock: Clock = Depends(get_clock),
) -> TaskApplicationService:
    return TaskApplicationService(task_repo, app_repo, clock=clock)


def get_actor_context(current_user: dict = Depends(get_current_user)) -> ActorContext:
    return ActorContext(
        user_id=str(current_user.get("_id", "")),
        role=str(current_user.get("role", "CLIENT")),
        email=current_user.get("email"),
        status=str(current_user.get("status", "Active")),
    )
