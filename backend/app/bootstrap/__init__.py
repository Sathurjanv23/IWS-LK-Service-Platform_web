"""Application bootstrap and composition root exports."""

from typing import TYPE_CHECKING, Any

from app.bootstrap.providers import (
    authorize_with_facts,
    get_actor_context,
    get_application_repository,
    get_authorization_engine,
    get_authorization_resolver,
    get_authz_audit_logger,
    get_clock,
    get_identity_profile_service,
    get_policy_principal,
    get_review_repository,
    get_settings,
    get_task_application_service,
    get_task_repository,
    get_user_repository,
    require_any_permission,
    require_permission,
)

if TYPE_CHECKING:
    from app.bootstrap.app_factory import create_app


def __getattr__(name: str) -> Any:
    if name == "create_app":
        from app.bootstrap.app_factory import create_app

        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "authorize_with_facts",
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
    "get_authorization_engine",
    "get_authorization_resolver",
    "get_authz_audit_logger",
    "get_policy_principal",
    "require_permission",
    "require_any_permission",
]
