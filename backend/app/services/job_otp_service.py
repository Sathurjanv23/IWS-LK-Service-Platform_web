"""
Secure Job OTP Service:
Handles single-use, HMAC-SHA256 hashed, time-limited, rate-limited OTPs
for verifying physical job start and job completion confirmation between client and worker.
"""

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Tuple, Optional

from fastapi import HTTPException
from app.config import settings
from app.database import job_otp_collection, tasks_collection, notifications_collection
from app.utils.helpers import parse_object_id, create_notification, TASK_STATUS

logger = logging.getLogger(__name__)

OTP_VALIDITY_MINUTES = 15
MAX_ATTEMPTS = 5


def _hash_otp(task_id: str, otp: str, otp_type: str) -> str:
    """Compute HMAC-SHA256 digest of (task_id:otp_type:otp) using SECRET_KEY."""
    message = f"{task_id}:{otp_type}:{otp}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()


def generate_job_otp(task_id: str, client_id: str, otp_type: str = "START") -> str:
    """
    Generate a cryptographically secure 6-digit OTP for job start or job completion.
    Stored as HMAC-SHA256 digest in MongoDB with TTL.
    """
    otp = f"{secrets.randbelow(900000) + 100000}"
    otp_hash = _hash_otp(task_id, otp, otp_type)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=OTP_VALIDITY_MINUTES)

    # Upsert OTP document for this task & type
    job_otp_collection.update_one(
        {"task_id": task_id, "otp_type": otp_type},
        {
            "$set": {
                "task_id": task_id,
                "client_id": client_id,
                "otp_type": otp_type,
                "otp_hash": otp_hash,
                "attempts": 0,
                "max_attempts": MAX_ATTEMPTS,
                "used": False,
                "created_at": now,
                "expires_at": expires_at,
            }
        },
        upsert=True,
    )

    logger.info("Generated secure %s OTP for task %s", otp_type, task_id)
    return otp


def verify_job_otp(task_id: str, entered_otp: str, otp_type: str = "START") -> Tuple[bool, str]:
    """
    Validate entered OTP against stored HMAC-SHA256 digest.
    Enforces single-use, expiry, and max attempt limit.
    """
    now = datetime.now(timezone.utc)
    doc = job_otp_collection.find_one({"task_id": task_id, "otp_type": otp_type})

    if not doc:
        return False, "No active OTP found. Please ask the client to generate/share the OTP code."

    if doc.get("used", False):
        return False, "This OTP has already been used."

    # Check expiration
    expires_at = doc.get("expires_at")
    if expires_at:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now > expires_at:
            return False, "OTP has expired. Please ask the client to generate a new one."

    # Check attempt limit
    attempts = doc.get("attempts", 0)
    if attempts >= doc.get("max_attempts", MAX_ATTEMPTS):
        return False, "Too many incorrect attempts. Please ask the client to generate a new OTP."

    expected_hash = doc.get("otp_hash", "")
    actual_hash = _hash_otp(task_id, entered_otp.strip(), otp_type)

    if not hmac.compare_digest(expected_hash, actual_hash):
        job_otp_collection.update_one(
            {"_id": doc["_id"]},
            {"$inc": {"attempts": 1}}
        )
        remaining = max(0, MAX_ATTEMPTS - (attempts + 1))
        return False, f"Invalid OTP code. {remaining} attempt(s) remaining."

    # Invalidate OTP on successful match
    job_otp_collection.update_one(
        {"_id": doc["_id"]},
        {"$set": {"used": True, "verified_at": now}}
    )

    return True, "OTP verified successfully."
