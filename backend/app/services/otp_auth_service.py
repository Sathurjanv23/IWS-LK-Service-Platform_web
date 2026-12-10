"""Secure, persistent registration and email OTP workflow."""

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Tuple

from app.config import settings
from app.database import users_collection
from app.modules.identity.domain import HashScheme
from app.utils.auth import hash_password
from app.utils.helpers import send_email
from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

logger = logging.getLogger(__name__)

PUBLIC_REGISTRATION_ROLES = frozenset({"CLIENT", "WORKER", "BUSINESS"})

OTP_FIELDS = {
    "otp_hash": "", "otp_expires_at": "", "otp_attempts": "",
    "otp_last_sent_at": "", "otp_resend_count": "",
    "otp_resend_window_started_at": "", "otp_locked_until": "",
    "otp": "", "otp_expiry": "",
}


def utcnow():
    return datetime.now(timezone.utc)


def as_utc(value):
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def generate_otp() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(email: str, otp: str) -> str:
    """Compute HMAC-SHA256 hash of email + OTP using OTP_PEPPER."""
    message = f"{email.strip().lower()}:{otp.strip()}".encode("utf-8")
    return hmac.new(settings.OTP_PEPPER.encode("utf-8"), message, hashlib.sha256).hexdigest()


def build_otp_email(first_name: str, otp: str) -> Tuple[str, str]:
    """Return (plain_text, html_text) for OTP verification email."""
    name_display = first_name.strip() if first_name else "User"
    expire_mins = settings.OTP_EXPIRE_MINUTES

    plain_body = (
        f"Hello {name_display},\n\n"
        f"Your IWS.LK verification code is: {otp}\n\n"
        f"This code will expire in {expire_mins} minutes.\n\n"
        "If you did not request this code, please ignore this email.\n\n"
        "— The IWS.LK Team"
    )

    html_body = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>IWS.LK Email Verification</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f8fafc; padding: 40px 20px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width: 520px; background-color: #ffffff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06); border: 1px solid #e2e8f0;">
          <tr>
            <td style="background-color: #1F6E8C; padding: 28px 32px; text-align: center;">
              <h1 style="margin: 0; color: #ffffff; font-size: 24px; font-weight: 700; letter-spacing: 0.5px;">IWS.LK</h1>
              <p style="margin: 4px 0 0 0; color: #e2e8f0; font-size: 13px;">Service Marketplace Platform</p>
            </td>
          </tr>
          <tr>
            <td style="padding: 36px 32px;">
              <h2 style="margin: 0 0 16px 0; color: #0f172a; font-size: 20px; font-weight: 600;">Email Verification Code</h2>
              <p style="margin: 0 0 24px 0; color: #475569; font-size: 15px; line-height: 1.5;">
                Hello <strong>{name_display}</strong>,<br><br>
                Thank you for registering on <strong>IWS.LK</strong>. Please use the following 6-digit verification code to confirm your email address:
              </p>

              <div style="background-color: #f0f9ff; border: 2px dashed #0284c7; border-radius: 12px; padding: 20px; text-align: center; margin: 24px 0;">
                <span style="font-size: 34px; font-weight: 800; letter-spacing: 8px; color: #0369a1; font-family: monospace;">{otp}</span>
              </div>

              <p style="margin: 0 0 16px 0; color: #64748b; font-size: 14px; text-align: center;">
                ⏳ This code is valid for <strong>{expire_mins} minutes</strong>.
              </p>
              <p style="margin: 24px 0 0 0; color: #94a3b8; font-size: 12px; border-top: 1px solid #f1f5f9; padding-top: 16px; line-height: 1.4;">
                🔒 If you did not create an account on IWS.LK, please safely ignore this email. Do not share this code with anyone.
              </p>
            </td>
          </tr>
          <tr>
            <td style="background-color: #f8fafc; padding: 16px 32px; text-align: center; border-top: 1px solid #e2e8f0;">
              <p style="margin: 0; color: #94a3b8; font-size: 12px;">© {datetime.now().year} IWS.LK. All rights reserved.</p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return plain_body, html_body


def register(data):
    email = str(data.email).strip().lower()
    role = str(data.role).strip().upper()
    if role not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Administrative or unsupported roles cannot self-register.",
        )

    logger.info("Registration requested for %s (role: %s)", mask_email(email), role)

    existing = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})
    if existing:
        if existing.get("email_verified"):
            raise HTTPException(status_code=409, detail="An account with this email already exists.")

        now = utcnow()
        locked = as_utc(existing.get("otp_locked_until"))
        if locked and locked > now:
            remaining_mins = max(1, int((locked - now).total_seconds() // 60) + 1)
            raise HTTPException(
                status_code=423,
                detail=f"Verification is temporarily locked due to too many failed attempts. Try again in {remaining_mins} minutes.",
            )

        # User exists but is unverified (Pending) — atomically refresh details & issue new OTP
        otp = generate_otp()
        update_result = users_collection.update_one(
            {"_id": existing["_id"], "email_verified": False},
            {
                "$set": {
                    "normalized_email": email,
                    "first_name": data.first_name.strip(),
                    "last_name": data.last_name.strip(),
                    "phone": data.phone.strip(),
                    "role": role,
                    "district": data.district.strip(),
                    "town": data.town.strip(),
                    "password": hash_password(data.password),
                    "password_scheme": HashScheme.ARGON2ID.value,
                    "password_updated_at": now,
                    "otp_hash": hash_otp(email, otp),
                    "otp_expires_at": now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
                    "otp_attempts": 0,
                    "otp_last_sent_at": now,
                    "otp_resend_count": int(existing.get("otp_resend_count", 0)),
                    "otp_resend_window_started_at": existing.get("otp_resend_window_started_at") or now,
                },
            },
        )
        if getattr(update_result, "matched_count", 0) != 1:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")

        plain_msg, html_msg = build_otp_email(data.first_name.strip(), otp)
        if not send_email(email, "IWS.LK - Email Verification Code", plain_msg, html_body=html_msg, raise_on_error=False):
            logger.warning("OTP email delivery failed for pending account %s", mask_email(email))
            raise HTTPException(
                status_code=503,
                detail="Unable to send verification email. Please check your email address or try resending OTP.",
            )
        logger.info("OTP email sent successfully for pending account %s", mask_email(email))
        return {
            "success": True,
            "message": "Registration is pending. A new verification OTP has been sent to your email.",
            "email": email,
            "requires_verification": True,
        }

    now = utcnow()
    otp = generate_otp()
    user_doc = {
        "first_name": data.first_name.strip(),
        "last_name": data.last_name.strip(),
        "email": email,
        "normalized_email": email,
        "phone": data.phone.strip(),
        "role": role,
        "district": data.district.strip(),
        "town": data.town.strip(),
        "password": hash_password(data.password),
        "password_scheme": HashScheme.ARGON2ID.value,
        "password_updated_at": now,
        "created_at": now,
        "status": "Pending",
        "email_verified": False,
        "otp_hash": hash_otp(email, otp),
        "otp_expires_at": now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        "otp_attempts": 0,
        "otp_last_sent_at": now,
        "otp_resend_count": 0,
        "otp_resend_window_started_at": now,
        "skills": [],
        "bio": "",
        "experience": "",
        "preferred_categories": [],
        "availability": True,
        "average_rating": 0.0,
        "review_count": 0,
    }

    try:
        result = users_collection.insert_one(user_doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    logger.info("Pending account created for %s", mask_email(email))
    plain_msg, html_msg = build_otp_email(data.first_name.strip(), otp)

    if not send_email(email, "IWS.LK - Email Verification Code", plain_msg, html_body=html_msg, raise_on_error=False):
        logger.warning("OTP email delivery failed for %s", mask_email(email))
        raise HTTPException(
            status_code=503,
            detail="Unable to send verification email. Please check your email configuration or try resending OTP.",
        )

    logger.info("OTP email sent successfully for %s", mask_email(email))
    return {
        "success": True,
        "message": "Account created successfully. Please verify your email.",
        "user_id": str(result.inserted_id),
        "email": email,
        "requires_verification": True,
    }


def verify(data):
    email = str(data.email).strip().lower()
    otp_candidate = str(data.otp).strip()

    if not otp_candidate.isdigit() or len(otp_candidate) != 6:
        raise HTTPException(status_code=400, detail="OTP must be exactly 6 digits.")

    user = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})
    if not user:
        raise HTTPException(status_code=404, detail="Account not found. Please register first.")

    if user.get("email_verified"):
        raise HTTPException(status_code=409, detail="Email is already verified. You can now log in.")

    now = utcnow()
    locked = as_utc(user.get("otp_locked_until"))
    if locked and locked > now:
        remaining_mins = max(1, int((locked - now).total_seconds() // 60) + 1)
        raise HTTPException(
            status_code=423,
            detail=f"Verification is temporarily locked due to too many failed attempts. Try again in {remaining_mins} minutes.",
        )

    if int(user.get("otp_attempts", 0)) >= settings.OTP_MAX_ATTEMPTS:
        users_collection.update_one(
            {"_id": user["_id"], "email_verified": False},
            {"$set": {"otp_locked_until": now + timedelta(minutes=settings.OTP_LOCK_MINUTES)}},
        )
        raise HTTPException(
            status_code=423,
            detail=f"Too many incorrect attempts. Verification is locked for {settings.OTP_LOCK_MINUTES} minutes.",
        )

    saved_hash = user.get("otp_hash")
    expires = as_utc(user.get("otp_expires_at"))

    if not saved_hash or not expires:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new one.")

    if expires <= now:
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new OTP.")

    if not hmac.compare_digest(saved_hash, hash_otp(email, otp_candidate)):
        updated = users_collection.find_one_and_update(
            {
                "_id": user["_id"],
                "email_verified": False,
                "otp_hash": saved_hash,
                "otp_attempts": {"$lt": settings.OTP_MAX_ATTEMPTS},
            },
            {"$inc": {"otp_attempts": 1}},
            return_document=ReturnDocument.AFTER,
        )
        attempts = (updated or user).get("otp_attempts", settings.OTP_MAX_ATTEMPTS)
        if attempts >= settings.OTP_MAX_ATTEMPTS:
            users_collection.update_one(
                {"_id": user["_id"], "email_verified": False},
                {"$set": {"otp_locked_until": now + timedelta(minutes=settings.OTP_LOCK_MINUTES)}},
            )
            logger.warning("OTP verification rejected and locked for %s", mask_email(email))
            raise HTTPException(
                status_code=423,
                detail=f"Too many incorrect attempts. Verification is locked for {settings.OTP_LOCK_MINUTES} minutes.",
            )
        logger.info("OTP verification failed for %s (attempt %d/%d)", mask_email(email), attempts, settings.OTP_MAX_ATTEMPTS)
        raise HTTPException(status_code=400, detail="Invalid OTP. Please check the code sent to your email.")

    result = users_collection.update_one(
        {
            "_id": user["_id"],
            "email_verified": False,
            "otp_hash": saved_hash,
            "otp_attempts": {"$lt": settings.OTP_MAX_ATTEMPTS},
        },
        {
            "$set": {
                "email_verified": True,
                "status": "Active",
                "verified_at": now,
                "normalized_email": email,
            },
            "$unset": OTP_FIELDS,
        },
    )
    if result.modified_count != 1:
        raise HTTPException(status_code=409, detail="OTP was already used or replaced. Please request a new one.")

    logger.info("OTP verified successfully for %s", mask_email(email))
    return {"success": True, "message": "Email verified successfully. You can now log in."}


def resend(data):
    email = str(data.email).strip().lower()
    user = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})

    if not user:
        raise HTTPException(status_code=404, detail="Account not found. Please register first.")

    if user.get("email_verified"):
        return {"success": True, "message": "Email is already verified. You can log in."}

    now = utcnow()
    locked = as_utc(user.get("otp_locked_until"))
    if locked and locked > now:
        remaining_mins = max(1, int((locked - now).total_seconds() // 60) + 1)
        raise HTTPException(
            status_code=423,
            detail=f"Account is temporarily locked. Try again in {remaining_mins} minutes.",
        )

    last_sent = as_utc(user.get("otp_last_sent_at"))
    if last_sent:
        elapsed = (now - last_sent).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            retry = max(1, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))
            logger.info("OTP resend rejected by cooldown for %s (%ds remaining)", mask_email(email), retry)
            raise HTTPException(status_code=429, detail=f"Please wait {retry} seconds before requesting another OTP.")

    window = as_utc(user.get("otp_resend_window_started_at"))
    count = int(user.get("otp_resend_count", 0))
    if not window or now - window >= timedelta(hours=1):
        window, count = now, 0

    if count >= settings.OTP_MAX_RESENDS_PER_HOUR:
        logger.info("OTP resend rejected by hourly limit for %s", mask_email(email))
        raise HTTPException(status_code=429, detail="Hourly OTP resend limit reached. Please try again later.")

    otp = generate_otp()
    cas_filter = {"_id": user["_id"], "email_verified": False}
    if "otp_last_sent_at" in user:
        cas_filter["otp_last_sent_at"] = user["otp_last_sent_at"]
    if "otp_resend_count" in user:
        cas_filter["otp_resend_count"] = user["otp_resend_count"]

    result = users_collection.update_one(
        cas_filter,
        {
            "$set": {
                "otp_hash": hash_otp(email, otp),
                "otp_expires_at": now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
                "otp_attempts": 0,
                "otp_last_sent_at": now,
                "otp_resend_count": count + 1,
                "otp_resend_window_started_at": window,
            },
            "$unset": {"otp": "", "otp_expiry": "", "otp_locked_until": ""},
        },
    )
    if result.modified_count != 1:
        raise HTTPException(
            status_code=429,
            detail="OTP resend already in progress or cooldown active. Please wait before retrying.",
        )

    first_name = user.get("first_name", "")
    plain_msg, html_msg = build_otp_email(first_name, otp)
    if not send_email(email, "IWS.LK - New Verification Code", plain_msg, html_body=html_msg, raise_on_error=False):
        logger.warning("OTP resend delivery failed for %s", mask_email(email))
        raise HTTPException(status_code=503, detail="Unable to send verification email. Please try again later.")

    logger.info("OTP resend delivered successfully for %s", mask_email(email))
    return {"success": True, "message": "A new OTP has been sent to your email."}

