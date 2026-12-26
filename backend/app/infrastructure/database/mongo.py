"""
Centralized MongoDB lifecycle management, pooling, timeouts, index registration,
dependency injection provider, and PyMongo error translation.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, OperationFailure, PyMongoError

from app.core.settings import DatabaseSettings
from app.shared.errors import DuplicateResourceError, ExternalDependencyError

logger = logging.getLogger(__name__)


def translate_mongo_error(exc: Exception) -> Exception:
    """Map PyMongo exceptions to domain-safe application errors without leaking internals."""
    if isinstance(exc, DuplicateKeyError):
        return DuplicateResourceError("Resource already exists")
    if isinstance(exc, PyMongoError):
        return ExternalDependencyError("Database operation failed")
    return exc


def to_mongo_utc(value: datetime) -> datetime:
    """Convert any datetime to UTC with naive tzinfo matching PyMongo storage semantics."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def from_mongo_utc(value: Any) -> Optional[datetime]:
    """Normalize persisted MongoDB datetimes back to timezone-aware UTC datetimes."""
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class MongoDatabaseManager:
    """Explicit MongoDB client lifecycle manager with configurable pools and timeouts."""

    def __init__(
        self,
        db_settings: DatabaseSettings,
        client_factory: Optional[Callable[..., MongoClient]] = None,
    ) -> None:
        self._settings = db_settings
        self._client_factory = client_factory or MongoClient
        self._client: Optional[MongoClient] = None

    def connect(self) -> MongoClient:
        if self._client is None:
            self._client = self._client_factory(
                self._settings.url,
                connectTimeoutMS=self._settings.connect_timeout_ms,
                serverSelectionTimeoutMS=self._settings.server_selection_timeout_ms,
                maxPoolSize=self._settings.max_pool_size,
                minPoolSize=self._settings.min_pool_size,
            )
        return self._client

    def get_database(self) -> Database:
        client = self.connect()
        return client[self._settings.name]

    def ping(self) -> bool:
        try:
            self.connect().admin.command("ping")
            return True
        except PyMongoError:
            return False

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            finally:
                self._client = None


def ensure_indexes(db: Database) -> None:
    """Create required MongoDB indexes idempotently across all collections."""
    try:
        db["users"].create_index([("email", ASCENDING)], unique=True)
        db["users"].create_index([("normalized_email", ASCENDING)], unique=True, sparse=True)
        db["users"].create_index([("google_id", ASCENDING)], unique=True, sparse=True)
        db["users"].create_index(
            [
                ("external_identities.provider", ASCENDING),
                ("external_identities.provider_subject", ASCENDING),
            ],
            unique=True,
            sparse=True,
        )
        db["users"].create_index([("role", ASCENDING)])
        db["users"].create_index([("status", ASCENDING)])
        db["users"].create_index([("login_locked_until", ASCENDING)])
        db["users"].create_index([("district", ASCENDING), ("town", ASCENDING)])
        db["users"].create_index([("average_rating", DESCENDING)])

        db["auth_sessions"].create_index([("session_id", ASCENDING)], unique=True)
        db["auth_sessions"].create_index([("user_id", ASCENDING)])
        db["auth_sessions"].create_index([("token_family_id", ASCENDING)])
        db["auth_sessions"].create_index([("refresh_token_digest", ASCENDING)], unique=True, sparse=True)
        db["auth_sessions"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["auth_tokens"].create_index([("token_hash", ASCENDING)], unique=True)
        db["auth_tokens"].create_index([("user_id", ASCENDING), ("purpose", ASCENDING)])
        db["auth_tokens"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["auth_audit_logs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db["auth_audit_logs"].create_index([("event_type", ASCENDING), ("created_at", DESCENDING)])
        db["auth_audit_logs"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["webauthn_credentials"].create_index([("credential_id", ASCENDING)], unique=True)
        db["webauthn_credentials"].create_index([("user_id", ASCENDING)])

        db["auth_rate_limits"].create_index([("bucket_key", ASCENDING)], unique=True)
        db["auth_rate_limits"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["auth_mfa_challenges"].create_index([("jti", ASCENDING)], unique=True)
        db["auth_mfa_challenges"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["tasks"].create_index([("status", ASCENDING)])
        db["tasks"].create_index([("client_id", ASCENDING)])
        db["tasks"].create_index([("assigned_worker_id", ASCENDING)])
        db["tasks"].create_index([("category", ASCENDING)])
        db["tasks"].create_index([("district", ASCENDING)])
        db["tasks"].create_index([("created_at", DESCENDING)])

        db["applications"].create_index([("task_id", ASCENDING), ("worker_id", ASCENDING)], unique=True)
        db["applications"].create_index([("worker_id", ASCENDING)])
        db["applications"].create_index([("client_id", ASCENDING)])
        db["applications"].create_index([("status", ASCENDING)])

        db["notifications"].create_index([("user_id", ASCENDING)])
        db["notifications"].create_index([("read", ASCENDING)])
        db["notifications"].create_index([("created_at", DESCENDING)])

        db["messages"].create_index([("task_id", ASCENDING)])
        db["messages"].create_index([("sender_id", ASCENDING)])
        db["messages"].create_index([("created_at", ASCENDING)])

        db["reviews"].create_index([("task_id", ASCENDING), ("reviewer_id", ASCENDING)], unique=True)
        db["reviews"].create_index([("reviewee_id", ASCENDING)])

        db["tokens"].create_index([("token", ASCENDING)], unique=True)
        db["tokens"].create_index([("email", ASCENDING)])
        db["tokens"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["job_otps"].create_index([("task_id", ASCENDING), ("otp_type", ASCENDING)])
        db["job_otps"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

        db["invoices"].create_index([("invoice_number", ASCENDING)], unique=True)
        db["invoices"].create_index([("task_id", ASCENDING)])
        db["invoices"].create_index([("client_id", ASCENDING)])
        db["invoices"].create_index([("worker_id", ASCENDING)])

        db["ai_predictions"].create_index([("prediction_type", ASCENDING)])
        db["ai_predictions"].create_index([("created_at", DESCENDING)])

        db["emergency_requests"].create_index([("client_id", ASCENDING)])
        db["emergency_requests"].create_index([("status", ASCENDING)])
        db["emergency_requests"].create_index([("created_at", DESCENDING)])

        db["audit_log"].create_index([("admin_id", ASCENDING)])
        db["audit_log"].create_index([("created_at", DESCENDING)])

        db["files"].create_index([("file_id", ASCENDING)], unique=True)
        db["files"].create_index([("owner_id", ASCENDING)])
        db["files"].create_index([("task_id", ASCENDING)])

        _ensure_authorization_indexes(db)

        logger.info("MongoDB indexes created/verified successfully.")
    except OperationFailure as exc:
        logger.warning("Index creation warning (may already exist): %s", exc)
    except Exception as exc:
        logger.error("Failed to create indexes: %s", exc)
        raise


def _ensure_authorization_indexes(db: Database) -> None:
    """Register additive indexes for authorization grants, audit events, and policy meta."""
    db["authz_role_grants"].create_index([("grant_id", ASCENDING)], unique=True)
    db["authz_role_grants"].create_index(
        [("active_grant_key", ASCENDING)],
        unique=True,
        sparse=True,
    )
    db["authz_role_grants"].create_index(
        [("user_id", ASCENDING), ("revoked_at", ASCENDING), ("expires_at", ASCENDING)]
    )
    db["authz_role_grants"].create_index([("role_id", ASCENDING), ("revoked_at", ASCENDING)])

    db["authz_audit_logs"].create_index([("event_id", ASCENDING)], unique=True)
    db["authz_audit_logs"].create_index(
        [("actor_user_id", ASCENDING), ("occurred_at", DESCENDING)]
    )
    db["authz_audit_logs"].create_index(
        [("target_user_id", ASCENDING), ("occurred_at", DESCENDING)]
    )
    db["authz_audit_logs"].create_index(
        [("decision_outcome", ASCENDING), ("occurred_at", DESCENDING)]
    )
    db["authz_audit_logs"].create_index(
        [("correlation_id", ASCENDING), ("occurred_at", DESCENDING)]
    )
    db["authz_audit_logs"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

    db["authz_policy_meta"].create_index([("meta_key", ASCENDING)], unique=True)

    # FEAT-006 multi-tenant organization collections (additive)
    db["organizations"].create_index([("organization_id", ASCENDING)], unique=True)
    db["organizations"].create_index([("slug", ASCENDING)], unique=True)
    db["organizations"].create_index([("owner_user_id", ASCENDING), ("status", ASCENDING)])
    db["organizations"].create_index([("status", ASCENDING), ("updated_at", DESCENDING)])

    db["organization_settings"].create_index([("organization_id", ASCENDING)], unique=True)

    db["organization_members"].create_index([("member_id", ASCENDING)], unique=True)
    db["organization_members"].create_index([("organization_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
    db["organization_members"].create_index([("active_member_key", ASCENDING)], unique=True, sparse=True)
    db["organization_members"].create_index([("user_id", ASCENDING), ("status", ASCENDING)])
    db["organization_members"].create_index([("organization_id", ASCENDING), ("role", ASCENDING), ("status", ASCENDING)])

    db["organization_invitations"].create_index([("invite_id", ASCENDING)], unique=True)
    db["organization_invitations"].create_index([("token_hash", ASCENDING)], unique=True)
    db["organization_invitations"].create_index([("active_pending_key", ASCENDING)], unique=True, sparse=True)
    db["organization_invitations"].create_index([("invited_email", ASCENDING), ("status", ASCENDING), ("expires_at", ASCENDING)])
    db["organization_invitations"].create_index([("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)])

    db["organization_audit_logs"].create_index([("event_id", ASCENDING)], unique=True)
    db["organization_audit_logs"].create_index([("organization_id", ASCENDING), ("occurred_at", DESCENDING)])
    db["organization_audit_logs"].create_index([("actor_user_id", ASCENDING), ("occurred_at", DESCENDING)])
    db["organization_audit_logs"].create_index([("organization_id", ASCENDING), ("event_type", ASCENDING), ("occurred_at", DESCENDING)])

    # Additive sparse tenant scoping indexes preserving legacy personal documents
    db["tasks"].create_index([("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)], sparse=True)
    db["applications"].create_index([("organization_id", ASCENDING), ("task_id", ASCENDING)], sparse=True)
    db["files"].create_index([("organization_id", ASCENDING), ("owner_id", ASCENDING)], sparse=True)
    db["auth_sessions"].create_index([("active_organization_id", ASCENDING)], sparse=True)
