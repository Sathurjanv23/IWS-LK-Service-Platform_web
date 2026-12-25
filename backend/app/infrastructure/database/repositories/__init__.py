"""MongoDB repository adapter implementations."""

from app.infrastructure.database.repositories.audit_repository import MongoAuthAuditRepository
from app.infrastructure.database.repositories.authz_audit_repository import (
    MongoAuthzAuditRepository,
)
from app.infrastructure.database.repositories.authz_grant_repository import (
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.database.repositories.rate_limit_repository import MongoAuthRateLimiter
from app.infrastructure.database.repositories.review_repository import MongoReviewRepository
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.database.repositories.task_repository import (
    MongoApplicationRepository,
    MongoTaskRepository,
)
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository

__all__ = [
    "MongoAuthAuditRepository",
    "MongoAuthzAuditRepository",
    "MongoPolicyVersionRepository",
    "MongoRoleGrantRepository",
    "MongoMfaRepository",
    "MongoPasskeyRepository",
    "MongoAuthRateLimiter",
    "MongoAuthTokenRepository",
    "MongoUserRepository",
    "MongoSessionRepository",
    "MongoTaskRepository",
    "MongoApplicationRepository",
    "MongoReviewRepository",
]
