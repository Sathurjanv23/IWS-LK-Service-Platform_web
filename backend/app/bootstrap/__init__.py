"""Application bootstrap and composition root exports."""

from app.bootstrap.app_factory import create_app
from app.bootstrap.providers import (
    get_actor_context,
    get_application_repository,
    get_clock,
    get_identity_profile_service,
    get_review_repository,
    get_settings,
    get_task_application_service,
    get_task_repository,
    get_user_repository,
)

__all__ = [
    "create_app",
    "get_settings",
    "get_clock",
    "get_user_repository",
    "get_task_repository",
    "get_application_repository",
    "get_review_repository",
    "get_identity_profile_service",
    "get_task_application_service",
    "get_actor_context",
]
