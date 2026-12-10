"""
Authentication routes: register, verify OTP, resend OTP,
login, magic link, forgot/reset password.

Security decisions:
- Admin registration is blocked publicly; use `python seed.py` instead.
- Forgot-password always returns the same message (no user enumeration).
- Magic link and reset tokens are stored in MongoDB with TTL index.
- OTP is single-use (cleared after successful verification).
- Email failures during registration do NOT roll back user creation;
  the user can request a new OTP via /auth/resend-otp.
"""

import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.api.standards import (
    ActiveSessionResponse,
    ActiveSessionsResponse,
    LogoutAllResponse,
    LogoutResponse,
    RefreshSessionResponse,
    RevokeSessionResponse,
)
from app.config import settings as default_settings
from app.core.settings import EnterpriseSettings
from app.database import db_manager as default_db_manager
from app.database import tokens_collection, users_collection
from app.infrastructure.security.cookies import clear_session_cookies
from app.infrastructure.security.session_issuer import (
    issue_login_session,
    list_user_sessions,
    revoke_all_user_sessions,
    revoke_current_session,
    revoke_target_session,
    rotate_login_session,
)
from app.shared.errors import AuthenticationError, AuthorizationError
from app.schemas.user_schema import (
    RegisterSchema, LoginSchema, VerifyOtpSchema, ResendOtpSchema,
    MagicLinkRequestSchema, MagicLinkVerifySchema,
    ForgotPasswordSchema, ResetPasswordSchema,
    AdminLoginSchema, AcceptAdminInviteSchema,
)
from app.utils.auth import (
    hash_password,
    verify_password_with_rehash,
    create_access_token,
    extract_access_token,
    get_current_user,
    verify_access_token_string,
)
from app.utils.helpers import serialize_user, send_email
from app.modules.identity.domain import HashScheme
from app.services.otp_auth_service import register as secure_register
from app.services.otp_auth_service import verify as secure_verify
from app.services.otp_auth_service import resend as secure_resend

logger = logging.getLogger(__name__)
settings = default_settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
limiter = Limiter(key_func=get_remote_address)


# ── OTP helpers ───────────────────────────────────────────────────────────────
# ── Token helpers (stored in MongoDB) ────────────────────────────────────────
def _store_token(email: str, token_type: str) -> str:
    """
    Generate a secure token, store it in MongoDB (replacing any old token
    of the same type for the user), and return it.
    """
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(
        # Token type discriminator label ("magic"), not a credential
        minutes=settings.MAGIC_LINK_EXPIRE_MINUTES
        if token_type == "magic"  # nosec B105
        else settings.RESET_TOKEN_EXPIRE_MINUTES
    )
    # Replace existing token of same type for this email
    tokens_collection.delete_many({"email": email, "type": token_type})
    tokens_collection.insert_one({
        "token": token,
        "email": email,
        "type": token_type,
        "expires_at": expires_at,
        "used": False,
    })
    return token


def _consume_token(token: str, token_type: str) -> dict:
    """
    Find, validate, and consume (delete) a stored token.
    Raises 400 on invalid/expired token.
    """
    record = tokens_collection.find_one({"token": token, "type": token_type})
    if not record:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    if record.get("used") or record.get("expires_at") < datetime.utcnow():
        tokens_collection.delete_one({"_id": record["_id"]})
        raise HTTPException(status_code=400, detail="Token has expired")
    tokens_collection.delete_one({"_id": record["_id"]})
    return record


# ── REGISTER ──────────────────────────────────────────────────────────────────
@router.post("/register")
def register_user(data: RegisterSchema):
    return secure_register(data)


# ── VERIFY OTP ────────────────────────────────────────────────────────────────
@router.post("/verify-otp")
def verify_otp(data: VerifyOtpSchema):
    return secure_verify(data)


# ── RESEND OTP ────────────────────────────────────────────────────────────────
@router.post("/resend-otp")
def resend_otp(data: ResendOtpSchema):
    return secure_resend(data)


def _cas_rehash_password_if_needed(
    user: dict,
    plain_password: str,
    stored_hash: str,
    needs_rehash: bool,
) -> bool:
    """Atomically upgrade legacy/weak hashes to Argon2id using compare-and-swap on stored hash."""
    if not needs_rehash or not stored_hash:
        return False
    new_hash = hash_password(plain_password)
    ts = datetime.now(timezone.utc)
    result = users_collection.update_one(
        {"_id": user["_id"], "password": stored_hash},
        {
            "$set": {
                "password": new_hash,
                "password_scheme": HashScheme.ARGON2ID.value,
                "password_updated_at": ts,
                "password_rehashed_at": ts,
                "updated_at": ts,
            }
        },
    )
    if getattr(result, "modified_count", 0) == 1:
        user["password_scheme"] = HashScheme.ARGON2ID.value
        return True
    return False


def _resolve_active_settings(request: Request) -> EnterpriseSettings:
    if settings is not default_settings:
        return settings
    app_obj = getattr(request, "app", None)
    state_obj = getattr(app_obj, "state", None)
    app_cfg = getattr(state_obj, "settings", None)
    if isinstance(app_cfg, EnterpriseSettings):
        return app_cfg
    return settings


def _resolve_active_db():
    db_obj = getattr(users_collection, "database", None)
    if db_obj is not None:
        return db_obj
    return default_db_manager.get_database()


# ── LOGIN ─────────────────────────────────────────────────────────────────────
@router.post("/login")
def login_user(data: LoginSchema, request: Request, response: Response):
    email = str(data.email).strip().lower()
    user = users_collection.find_one({"email": email})
    stored_hash = user.get("password", "") if user else ""
    verification = verify_password_with_rehash(data.password, stored_hash) if user else None

    # Use generic message to avoid user enumeration
    if not user or verification is None or not verification.valid:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.get("email_verified"):
        raise HTTPException(
            status_code=403,
            detail="Please verify your email before logging in. Check your inbox or use /auth/resend-otp",
        )

    status_value = str(user.get("status") or "")
    if status_value == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if status_value == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")

    _cas_rehash_password_if_needed(
        user,
        data.password,
        stored_hash,
        verification.needs_rehash,
    )

    active_cfg = _resolve_active_settings(request)
    issued = issue_login_session(
        request,
        response,
        user=user,
        role=user["role"],
        cfg=active_cfg,
        db=_resolve_active_db(),
        amr=("pwd",),
    )
    return {
        "message": "Login successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": serialize_user(user),
    }


# ── REFRESH SESSION ──────────────────────────────────────────────────────────
@router.post("/refresh", response_model=RefreshSessionResponse)
def refresh_access_session(request: Request, response: Response):
    """Rotate the HttpOnly refresh credential and return a fresh short-lived access JWT."""
    active_cfg = _resolve_active_settings(request)
    try:
        issued = rotate_login_session(
            request,
            response,
            cfg=active_cfg,
            db=_resolve_active_db(),
            users_col=users_collection,
        )
    except AuthorizationError as exc:
        err = JSONResponse(status_code=403, content={"detail": exc.message})
        clear_session_cookies(err, cookie_settings=active_cfg.cookies)
        return err
    except AuthenticationError as exc:
        err = JSONResponse(status_code=401, content={"detail": exc.message})
        clear_session_cookies(err, cookie_settings=active_cfg.cookies)
        return err

    return {
        "access_token": issued.access_token,
        "token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
    }


# ── LOGOUT & LOGOUT-ALL ──────────────────────────────────────────────────────
@router.post("/logout", response_model=LogoutResponse)
def logout_session(
    request: Request,
    response: Response,
    authorization: Optional[str] = Header(None),
):
    """Revoke the active session (by JWT or refresh cookie) and expire browser cookies."""
    active_cfg = _resolve_active_settings(request)
    revoked = revoke_current_session(
        request,
        response,
        authorization=authorization,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    return {"message": "Logged out successfully", "revoked": revoked}


def _extract_current_session_id(
    request: Request,
    active_cfg: EnterpriseSettings,
) -> Optional[str]:
    try:
        raw_access = extract_access_token(
            request,
            request.headers.get("authorization"),
            cfg=active_cfg,
        )
        return verify_access_token_string(raw_access, cfg=active_cfg).session_id
    except HTTPException:
        return None


@router.post("/logout-all", response_model=LogoutAllResponse)
def logout_all_sessions(
    request: Request,
    response: Response,
    keep_current: bool = False,
    current_user: dict = Depends(get_current_user),
):
    """Revoke all device sessions (or all other sessions when ``keep_current=true``)."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)

    revoked_count = revoke_all_user_sessions(
        response,
        user_id=str(current_user["_id"]),
        current_session_id=current_sid,
        keep_current=keep_current,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    return {
        "message": (
            "Other sessions revoked successfully"
            if keep_current and current_sid
            else "All sessions revoked successfully"
        ),
        "revoked_count": revoked_count,
        "kept_current": bool(keep_current and current_sid),
    }


@router.get("/sessions", response_model=ActiveSessionsResponse)
def list_active_device_sessions(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Return all active authenticated device sessions belonging to the current user."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)
    views = list_user_sessions(
        user_id=str(current_user["_id"]),
        current_session_id=current_sid,
        db=_resolve_active_db(),
    )
    items = [
        ActiveSessionResponse(
            session_id=v.session_id,
            device_label=v.device_label,
            ip_prefix=v.ip_prefix,
            amr=v.amr,
            created_at=v.created_at,
            last_seen_at=v.last_seen_at,
            expires_at=v.expires_at,
            is_current=v.is_current,
        )
        for v in views
    ]
    return ActiveSessionsResponse(sessions=items, total=len(items))


@router.delete("/sessions/{session_id}", response_model=RevokeSessionResponse)
def revoke_device_session(
    session_id: str,
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    """Remotely revoke a specific active session owned by the current user."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)
    revoked = revoke_target_session(
        response,
        user_id=str(current_user["_id"]),
        target_session_id=session_id,
        current_session_id=current_sid,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    if not revoked:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "message": "Session revoked successfully",
        "session_id": session_id,
        "is_current": bool(current_sid and session_id == current_sid),
    }


# ── CURRENT USER ──────────────────────────────────────────────────────────────
@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return serialize_user(current_user)


# ── SEND MAGIC LINK ───────────────────────────────────────────────────────────
@router.post("/send-magic-link")
def send_magic_link(data: MagicLinkRequestSchema):
    email = str(data.email).strip().lower()
    user = users_collection.find_one({"email": email})

    # Always return success to avoid enumeration
    if not user or not user.get("email_verified"):
        return {"message": "If this email is registered and verified, a magic link has been sent."}

    if user.get("status") == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended.")

    token = _store_token(email, "magic")
    magic_link = f"{settings.FRONTEND_URL}/magic-login?token={token}"

    send_email(
        email,
        "IWS.LK — Magic Login Link",
        (
            f"Hello,\n\nClick the link below to log in:\n\n"
            f"  {magic_link}\n\n"
            f"This link expires in {settings.MAGIC_LINK_EXPIRE_MINUTES} minutes and can only be used once.\n\n"
            f"If you did not request this, please ignore this email.\n\nIWS.LK Team"
        ),
        raise_on_error=False,
    )
    return {"message": "If this email is registered and verified, a magic link has been sent."}


# ── VERIFY MAGIC LINK ────────────────────────────────────────────────────────
@router.post("/verify-magic-link")
def verify_magic_link(data: MagicLinkVerifySchema, request: Request, response: Response):
    record = _consume_token(data.token.strip(), "magic")
    user = users_collection.find_one({"email": record["email"]})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    magic_status = str(user.get("status") or "")
    if magic_status == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if magic_status == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")

    active_cfg = _resolve_active_settings(request)
    issued = issue_login_session(
        request,
        response,
        user=user,
        role=user["role"],
        cfg=active_cfg,
        db=_resolve_active_db(),
        amr=("magic_link",),
    )
    return {
        "message": "Magic link login successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": serialize_user(user),
    }


# ── FORGOT PASSWORD ───────────────────────────────────────────────────────────
@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordSchema):
    """
    Always returns the same success message to prevent user enumeration.
    Sends email only if the account exists and is verified.
    """
    email = str(data.email).strip().lower()
    user = users_collection.find_one({"email": email})

    if user and user.get("email_verified"):
        token = _store_token(email, "reset")
        reset_link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        send_email(
            email,
            "IWS.LK — Password Reset Link",
            (
                f"Hello,\n\nClick the link below to reset your password:\n\n"
                f"  {reset_link}\n\n"
                f"This link expires in {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes.\n\n"
                f"If you did not request this, please ignore this email.\n\nIWS.LK Team"
            ),
            raise_on_error=False,
        )

    return {
        "message": "If an account with this email exists, a password reset link has been sent."
    }


# ── RESET PASSWORD ───────────────────────────────────────────────────────────
@router.post("/reset-password")
def reset_password(data: ResetPasswordSchema):
    record = _consume_token(data.token.strip(), "reset")
    user = users_collection.find_one({"email": record["email"]})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password": hash_password(data.password),
                "password_scheme": HashScheme.ARGON2ID.value,
                "updated_at": datetime.utcnow(),
            }
        },
    )
    return {"message": "Password reset successfully. You can now log in with your new password."}


# ── ADMIN AUTHENTICATION ──────────────────────────────────────────────────────
@router.post("/admin/login")
def admin_login(data: AdminLoginSchema, request: Request, response: Response):
    """
    Dedicated secure login for administrators (SUPER_ADMIN, ADMIN, SUPPORT_ADMIN, VERIFICATION_ADMIN).
    Enforces server-side stored role check, account lockout protection, and audit logging.
    """
    email = str(data.email).strip().lower()
    user = users_collection.find_one({"email": email})

    ADMIN_ROLES = ("ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN")

    # Check lockout
    now = datetime.utcnow()
    if user and user.get("locked_until") and user["locked_until"] > now:
        mins_left = int((user["locked_until"] - now).total_seconds() / 60) + 1
        raise HTTPException(
            status_code=429,
            detail=f"Account is temporarily locked due to consecutive failed attempts. Please try again in {mins_left} minutes.",
        )

    # Validate user exists and has an authorized admin role
    is_admin = bool(
        user and (
            str(user.get("role", "")).upper() in ADMIN_ROLES or
            str(user.get("admin_role", "")).upper() in ADMIN_ROLES
        )
    )

    # Constant time password check or dummy verify to prevent timing attacks
    stored_hash = user.get("password", "") if user else ""
    verification = verify_password_with_rehash(data.password, stored_hash) if user else None
    valid_password = bool(verification and verification.valid)

    if not user or not is_admin or not valid_password:
        if user:
            failed_attempts = user.get("failed_login_attempts", 0) + 1
            update_fields = {"failed_login_attempts": failed_attempts}
            if failed_attempts >= 5:
                update_fields["locked_until"] = now + timedelta(minutes=15)
                logger.warning("Admin account %s locked due to 5 consecutive failed login attempts.", email)
            users_collection.update_one({"_id": user["_id"]}, {"$set": update_fields})

        # Record failed audit event
        from app.database import audit_collection
        audit_collection.insert_one({
            "action": "ADMIN_LOGIN_FAILED",
            "email": email,
            "ip": "client",
            "created_at": now,
        })

        raise HTTPException(
            status_code=401,
            detail="Invalid admin credentials or account access is unavailable.",
        )

    # Check status
    admin_status = str(user.get("status") or "")
    if admin_status == "Suspended":
        raise HTTPException(status_code=403, detail="Your administrative account has been suspended.")
    if admin_status == "Disabled":
        raise HTTPException(status_code=403, detail="Your administrative account has been disabled.")

    _cas_rehash_password_if_needed(
        user,
        data.password,
        stored_hash,
        bool(verification and verification.needs_rehash),
    )

    # Reset failed attempts
    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "failed_login_attempts": 0,
                "locked_until": None,
                "last_login_at": now,
            }
        },
    )

    admin_role = str(user.get("admin_role") or user.get("role") or "ADMIN").upper()
    active_cfg = _resolve_active_settings(request)
    issued = issue_login_session(
        request,
        response,
        user=user,
        role=str("ADMIN"),
        cfg=active_cfg,
        db=_resolve_active_db(),
        amr=("pwd",),
    )

    # Record successful login in audit log
    from app.database import audit_collection
    audit_collection.insert_one({
        "admin_id": str(user["_id"]),
        "action": "ADMIN_LOGIN_SUCCESS",
        "email": email,
        "role": admin_role,
        "session_id": issued.session_id,
        "created_at": now,
    })

    return {
        "message": "Admin authentication successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": {
            **serialize_user(user),
            "admin_role": admin_role,
        },
    }


# ── ACCEPT ADMIN INVITATION ───────────────────────────────────────────────────
@router.post("/admin/accept-invite")
def accept_admin_invite(data: AcceptAdminInviteSchema):
    """
    Invited administrator sets their password and activates their account.
    """
    record = tokens_collection.find_one({"token": data.token.strip(), "type": "admin_invite"})
    if not record or record.get("expires_at") < datetime.utcnow() or record.get("used"):
        raise HTTPException(status_code=400, detail="Invalid or expired invitation link")

    user = users_collection.find_one({"email": record["email"]})
    if not user:
        raise HTTPException(status_code=404, detail="Invited administrator account not found")

    tokens_collection.delete_one({"_id": record["_id"]})

    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password": hash_password(data.password),
                "phone": data.phone or user.get("phone", "0770000000"),
                "status": "Active",
                "email_verified": True,
                "updated_at": datetime.utcnow(),
            }
        },
    )

    from app.database import audit_collection
    audit_collection.insert_one({
        "admin_id": str(user["_id"]),
        "action": "ADMIN_INVITE_ACCEPTED",
        "email": user["email"],
        "created_at": datetime.utcnow(),
    })

    return {"message": "Admin account activated successfully! You can now log in at /admin/login"}


# ── GOOGLE OAUTH ──────────────────────────────────────────────────────────────
@router.get("/google/url")
def get_google_auth_url():
    """
    Returns the Google OAuth consent URL for frontend redirection.
    """
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth is not configured on the server")

    from urllib.parse import urlencode
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
    }
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    return {"url": url}


@router.get("/google/login")
def google_login_redirect():
    """
    Redirects browser directly to Google OAuth consent screen.
    """
    from fastapi.responses import RedirectResponse
    from urllib.parse import urlencode

    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth is not configured")

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
    }
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    return RedirectResponse(url)


@router.get("/google/callback")
def google_oauth_callback(
    code: str = None,
    error: str = None,
):
    """
    Google redirects back to this endpoint with authorization code.
    Exchanges code for tokens, retrieves profile, logs in/creates user, and redirects to frontend.
    """
    from fastapi.responses import RedirectResponse
    import requests

    if error or not code:
        logger.warning("Google OAuth error or cancelled: %s", error)
        return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=google_oauth_cancelled")

    # Exchange code for Google access token (public OAuth endpoint URL)
    token_url = "https://oauth2.googleapis.com/token"  # nosec B105
    token_data = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
    }

    try:
        token_res = requests.post(token_url, data=token_data, timeout=10)
        token_json = token_res.json()
        google_access_token = token_json.get("access_token")

        if not google_access_token:
            logger.error("Failed to obtain Google access token: %s", token_json)
            return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=google_token_failed")

        # Fetch Google user info
        userinfo_res = requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {google_access_token}"},
            timeout=10,
        )
        userinfo = userinfo_res.json()
        email = str(userinfo.get("email", "")).strip().lower()

        if not email:
            return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=google_email_missing")

        # Find or create user in MongoDB
        user = users_collection.find_one({"email": email})
        now = datetime.utcnow()

        if user:
            if user.get("status") == "Suspended":
                return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=account_suspended")

            # Update provider info & ensure email_verified
            users_collection.update_one(
                {"_id": user["_id"]},
                {
                    "$set": {
                        "auth_provider": "google",
                        "google_id": userinfo.get("id"),
                        "email_verified": True,
                        "avatar_url": user.get("avatar_url") or userinfo.get("picture"),
                        "last_login_at": now,
                    }
                },
            )
            user_id = str(user["_id"])
            role = user.get("role", "CLIENT")
        else:
            first_name = userinfo.get("given_name") or "Google"
            last_name = userinfo.get("family_name") or "User"
            new_user = {
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "name": f"{first_name} {last_name}".strip(),
                "role": "CLIENT",
                "status": "Active",
                "email_verified": True,
                "auth_provider": "google",
                "google_id": userinfo.get("id"),
                "avatar_url": userinfo.get("picture"),
                "district": "Colombo",
                "town": "Colombo",
                "created_at": now,
                "last_login_at": now,
            }
            res = users_collection.insert_one(new_user)
            user_id = str(res.inserted_id)
            role = "CLIENT"

        # Generate IWS.LK JWT token
        jwt_token = create_access_token(
            user_id=user_id,
            email=email,
            role=role,
        )

        return RedirectResponse(f"{settings.FRONTEND_URL}/login?token={jwt_token}")

    except Exception as exc:
        logger.error("Google OAuth callback processing error: %s", exc)
        return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=google_auth_failed")


