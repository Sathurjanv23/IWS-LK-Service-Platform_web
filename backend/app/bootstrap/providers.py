"""Centralized FastAPI dependency injection providers (Composition Root)."""

from fastapi import Depends
from pymongo.database import Database

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    enrich_actor_context,
    get_authorization_engine,
    get_authorization_resolver,
    get_authz_audit_logger,
    get_policy_principal,
    require_any_permission,
    require_permission,
)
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
from app.modules.authorization import PolicyPrincipal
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


def get_actor_context(
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(get_policy_principal),
) -> ActorContext:
    return enrich_actor_context(current_user, principal)


__all__ = [
    "authorize_with_facts",
    "enrich_actor_context",
    "get_actor_context",
    "get_application_repository",
    "get_authorization_engine",
    "get_authorization_resolver",
    "get_authz_audit_logger",
    "get_clock",
    "get_identity_profile_service",
    "get_policy_principal",
    "get_review_repository",
    "get_session_lifecycle_service",
    "get_session_policy_config",
    "get_session_repository",
    "get_session_revocation_service",
    "get_settings",
    "get_task_application_service",
    "get_task_repository",
    "get_user_repository",
    "require_any_permission",
    "require_permission",
]
