"""Verify enterprise package structure and backward-compatible module facades."""


def test_enterprise_package_exports():
    from app.database import client, create_indexes, db
    from app.infrastructure.database import MongoDatabaseManager, ensure_indexes, translate_mongo_error
    from app.infrastructure.security import create_access_token, get_current_user, require_roles
    from app.modules.administration.presentation import admin_router
    from app.modules.identity.presentation import auth_router, user_router
    from app.modules.jobs.presentation import application_router, client_router, task_router
    from app.modules.marketplace.presentation import recommendation_router
    from app.modules.notifications.presentation import chat_router, notification_router
    from app.modules.trust.presentation import review_router
    from app.modules.workers.presentation import worker_router

    assert client is not None and db is not None and callable(create_indexes)
    assert MongoDatabaseManager is not None and callable(ensure_indexes) and callable(translate_mongo_error)
    assert callable(create_access_token) and callable(get_current_user) and callable(require_roles)
    for r in (
        auth_router,
        user_router,
        worker_router,
        task_router,
        application_router,
        client_router,
        recommendation_router,
        notification_router,
        chat_router,
        review_router,
        admin_router,
    ):
        assert len(r.routes) > 0
