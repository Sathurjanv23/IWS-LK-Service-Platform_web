"""
MongoDB connection and collection handles.
Call create_indexes() once at application startup.
"""

import logging
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import OperationFailure
from app.config import settings

logger = logging.getLogger(__name__)

client = MongoClient(settings.MONGODB_URL)
db = client[settings.DATABASE_NAME]

# ── Collections ────────────────────────────────────────────────────────────────
users_collection         = db["users"]
tasks_collection         = db["tasks"]
applications_collection  = db["applications"]
notifications_collection = db["notifications"]
messages_collection      = db["messages"]
reviews_collection       = db["reviews"]
tokens_collection        = db["tokens"]       # auth tokens + reset tokens
invoices_collection      = db["invoices"]     # digital invoices & transactions
job_otp_collection       = db["job_otps"]     # job start & complete OTPs with TTL
ai_predictions_collection = db["ai_predictions"] # model logs & user feedback
emergency_collection     = db["emergency_requests"] # emergency SOS dispatches
audit_collection         = db["audit_log"]


def create_indexes():
    """Create required database indexes. Safe to call multiple times."""
    try:
        # Users
        users_collection.create_index([("email", ASCENDING)], unique=True)
        users_collection.create_index([("role", ASCENDING)])
        users_collection.create_index([("status", ASCENDING)])
        users_collection.create_index([("district", ASCENDING), ("town", ASCENDING)])
        users_collection.create_index([("average_rating", DESCENDING)])

        # Tasks
        tasks_collection.create_index([("status", ASCENDING)])
        tasks_collection.create_index([("client_id", ASCENDING)])
        tasks_collection.create_index([("assigned_worker_id", ASCENDING)])
        tasks_collection.create_index([("category", ASCENDING)])
        tasks_collection.create_index([("district", ASCENDING)])
        tasks_collection.create_index([("created_at", DESCENDING)])

        # Applications — unique: one application per worker per task
        applications_collection.create_index(
            [("task_id", ASCENDING), ("worker_id", ASCENDING)],
            unique=True,
        )
        applications_collection.create_index([("worker_id", ASCENDING)])
        applications_collection.create_index([("client_id", ASCENDING)])
        applications_collection.create_index([("status", ASCENDING)])

        # Notifications
        notifications_collection.create_index([("user_id", ASCENDING)])
        notifications_collection.create_index([("read", ASCENDING)])
        notifications_collection.create_index([("created_at", DESCENDING)])

        # Messages
        messages_collection.create_index([("task_id", ASCENDING)])
        messages_collection.create_index([("sender_id", ASCENDING)])
        messages_collection.create_index([("created_at", ASCENDING)])

        # Reviews — unique: one review per reviewer per task
        reviews_collection.create_index(
            [("task_id", ASCENDING), ("reviewer_id", ASCENDING)],
            unique=True,
        )
        reviews_collection.create_index([("reviewee_id", ASCENDING)])

        # Tokens (magic links / reset tokens)
        tokens_collection.create_index([("token", ASCENDING)], unique=True)
        tokens_collection.create_index([("email", ASCENDING)])
        tokens_collection.create_index(
            [("expires_at", ASCENDING)],
            expireAfterSeconds=0,  # TTL index
        )

        # Job OTPs (Job Start / Completion verification with auto-expiry TTL)
        job_otp_collection.create_index([("task_id", ASCENDING), ("otp_type", ASCENDING)])
        job_otp_collection.create_index(
            [("expires_at", ASCENDING)],
            expireAfterSeconds=0,  # TTL auto deletion
        )

        # Invoices
        invoices_collection.create_index([("invoice_number", ASCENDING)], unique=True)
        invoices_collection.create_index([("task_id", ASCENDING)])
        invoices_collection.create_index([("client_id", ASCENDING)])
        invoices_collection.create_index([("worker_id", ASCENDING)])

        # AI Predictions Log & Feedback
        ai_predictions_collection.create_index([("prediction_type", ASCENDING)])
        ai_predictions_collection.create_index([("created_at", DESCENDING)])

        # Emergency requests
        emergency_collection.create_index([("client_id", ASCENDING)])
        emergency_collection.create_index([("status", ASCENDING)])
        emergency_collection.create_index([("created_at", DESCENDING)])

        # Audit log
        audit_collection.create_index([("admin_id", ASCENDING)])
        audit_collection.create_index([("created_at", DESCENDING)])

        logger.info("MongoDB indexes created/verified successfully.")
        normalize_task_statuses()

    except OperationFailure as exc:
        logger.warning("Index creation warning (may already exist): %s", exc)
    except Exception as exc:
        logger.error("Failed to create indexes: %s", exc)
        raise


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