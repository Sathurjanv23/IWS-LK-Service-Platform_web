"""
MongoDB connection, centralized lifecycle manager, and collection handles.
"""

import logging
from pymongo.database import Database
from app.config import settings
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes

logger = logging.getLogger(__name__)

db_manager = MongoDatabaseManager(settings.database)
client = db_manager.connect()
db = db_manager.get_database()


def get_db() -> Database:
    """FastAPI dependency provider returning the managed MongoDB database."""
    return db_manager.get_database()


# ── Legacy Compatibility Collection Handles ───────────────────────────────────
users_collection          = db["users"]
tasks_collection          = db["tasks"]
applications_collection   = db["applications"]
notifications_collection  = db["notifications"]
messages_collection       = db["messages"]
reviews_collection        = db["reviews"]
tokens_collection         = db["tokens"]
invoices_collection       = db["invoices"]
job_otp_collection        = db["job_otps"]
ai_predictions_collection = db["ai_predictions"]
emergency_collection         = db["emergency_requests"]
audit_collection             = db["audit_log"]
authz_role_grants_collection = db["authz_role_grants"]
authz_audit_logs_collection  = db["authz_audit_logs"]
authz_policy_meta_collection = db["authz_policy_meta"]


def create_indexes():
    """Create required database indexes and normalize legacy statuses."""
    ensure_indexes(db)
    normalize_task_statuses()


def normalize_task_statuses():
    """Normalize legacy task status strings to canonical uppercase TASK_STATUS."""
    try:
        tasks_collection.update_many(
            {"status": {"$in": ["Open", "open", "available", "pending", "Pending"]}},
            {"$set": {"status": "OPEN"}},
        )
        tasks_collection.update_many(
            {"status": {"$in": ["Assigned", "assigned"]}},
            {"$set": {"status": "ASSIGNED"}},
        )
        tasks_collection.update_many(
            {"status": {"$in": ["In_Progress", "in_progress", "InProgress"]}},
            {"$set": {"status": "IN_PROGRESS"}},
        )
        tasks_collection.update_many(
            {"status": {"$in": ["Completed", "completed"]}},
            {"$set": {"status": "COMPLETED"}},
        )
        tasks_collection.update_many(
            {"status": {"$in": ["Cancelled", "cancelled"]}},
            {"$set": {"status": "CANCELLED"}},
        )
    except Exception as exc:
        logger.warning("Status normalization note: %s", exc)
