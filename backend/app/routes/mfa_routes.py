"""Authenticated MFA enrollment, status, disable, and recovery-code endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.api.standards import (
    MfaDisableResponse,
    MfaEnableResponse,
    MfaRecoveryCodesResponse,
    MfaStatusResponse,
    TotpSetupResponse,
)
from app.core.settings import EnterpriseSettings
from app.database import db_manager as default_db_manager
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.rate_limit_repository import MongoAuthRateLimiter
from app.infrastructure.security.audit_logger import record_auth_event
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.modules.identity.recovery_codes import generate_recovery_code_set
from app.schemas.user_schema import MfaReauthActionSchema, TotpConfirmSchema
from app.shared.errors import RateLimitError, ValidationError
from app.utils import auth as auth_utils
from app.utils.auth import get_current_user, verify_password_with_rehash
from fastapi import APIRouter, Depends, HTTPException, Request

router = APIRouter(prefix="/mfa", tags=["MFA"])


def _resolve_active_db() -> Any:
    db_obj = getattr(auth_utils.users_collection, "database", None)
    if db_obj is not None:
        return db_obj
    return default_db_manager.get_database()


def _resolve_cfg(request: Request) -> EnterpriseSettings:
    return auth_utils._resolve_auth_settings(request)


def _enforce_mfa_rate_limit(request: Request, *, user_id: str, cfg: EnterpriseSettings) -> None:
    rl = cfg.rate_limits
    try:
        AuthRateLimitService(MongoAuthRateLimiter(_resolve_active_db())).enforce(
            [(RateLimitPolicy("mfa_user", rl.mfa_per_user, rl.window_seconds), user_id)]
        )
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc


def _verify_step_up_reauth(
    *,
    user: dict[str, Any],
    data: MfaReauthActionSchema,
    cfg: EnterpriseSettings,
    now: datetime,
) -> None:
    """Require valid current password (when configured) or verified TOTP for sensitive MFA edits."""
    user_id = str(user["_id"])
    stored_hash = str(user.get("password") or "").strip()
    if stored_hash:
        candidate = data.current_password or ""
        if not candidate or not verify_password_with_rehash(candidate, stored_hash).valid:
            raise HTTPException(status_code=401, detail="Current password verification failed.")
        return

    envelope = str(user.get("mfa_totp_envelope") or "").strip()
    if not envelope or not (data.code or "").strip():
        raise HTTPException(
            status_code=401,
            detail="Verification code is required to complete this security action.",
        )
    try:
        slot = TotpService(cfg.MFA_ENCRYPTION_KEY).verify_matching_slot(
            user_id=user_id,
            encrypted_envelope=envelope,
            raw_code=data.code or "",
            used_slots=list(user.get("mfa_used_totp_slots") or ()),
            now=now,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    if slot is None or not MongoMfaRepository(_resolve_active_db()).claim_totp_slot(
        user_id, slot, now=now
    ):
        raise HTTPException(status_code=401, detail="Invalid verification code.")


@router.get("/status", response_model=MfaStatusResponse)
def get_mfa_status(current_user: dict = Depends(get_current_user)):
    """Return current user's MFA enrollment state without exposing secrets."""
    status = MongoMfaRepository(_resolve_active_db()).get_status(str(current_user["_id"]))
    if status is None:
        raise HTTPException(status_code=404, detail="User not found")
    return MfaStatusResponse(
        enabled=status.enabled,
        totp_configured=status.totp_configured,
        pending_setup=status.pending_setup,
        recovery_codes_remaining=status.recovery_codes_remaining,
        passkey_count=status.passkey_count,
        mfa_enrolled_at=status.mfa_enrolled_at,
    )


@router.post("/totp/setup", response_model=TotpSetupResponse)
def setup_totp_enrollment(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Generate a sealed pending TOTP secret and local SVG QR provisioning payload."""
    user_id = str(current_user["_id"])
    cfg = _resolve_cfg(request)
    _enforce_mfa_rate_limit(request, user_id=user_id, cfg=cfg)

    if current_user.get("mfa_enabled"):
        raise HTTPException(
            status_code=409,
            detail="MFA is already enabled. Disable existing MFA before re-configuring.",
        )

    totp_svc = TotpService(cfg.MFA_ENCRYPTION_KEY)
    envelope, bundle = totp_svc.generate_provisioning(
        user_id=user_id,
        email=str(current_user.get("email") or ""),
    )
    now = datetime.now(timezone.utc)
    if not MongoMfaRepository(_resolve_active_db()).save_pending_totp(user_id, envelope, now=now):
        raise HTTPException(status_code=404, detail="User not found")

    return TotpSetupResponse(
        otpauth_uri=bundle.otpauth_uri,
        qr_svg=bundle.qr_svg,
        manual_entry=bundle.manual_entry,
    )


@router.post("/totp/enable", response_model=MfaEnableResponse)
def enable_totp_enrollment(
    data: TotpConfirmSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Confirm pending TOTP code, activate MFA, and issue single-use recovery codes once."""
    user_id = str(current_user["_id"])
    cfg = _resolve_cfg(request)
    _enforce_mfa_rate_limit(request, user_id=user_id, cfg=cfg)

    if current_user.get("mfa_enabled"):
        raise HTTPException(status_code=409, detail="MFA is already enabled.")

    pending_envelope = str(current_user.get("mfa_pending_totp_envelope") or "").strip()
    if not pending_envelope:
        raise HTTPException(
            status_code=400,
            detail="No pending TOTP enrollment found. Start with /auth/mfa/totp/setup.",
        )

    now = datetime.now(timezone.utc)
    totp_svc = TotpService(cfg.MFA_ENCRYPTION_KEY)
    try:
        matched_slot = totp_svc.verify_matching_slot(
            user_id=user_id,
            encrypted_envelope=pending_envelope,
            raw_code=data.code,
            used_slots=[],
            now=now,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    if matched_slot is None:
        raise HTTPException(status_code=400, detail="Invalid authenticator verification code.")

    codes_bundle = generate_recovery_code_set(user_id=user_id, pepper=cfg.OTP_PEPPER, count=8)
    db = _resolve_active_db()
    activated = MongoMfaRepository(db).activate_totp(
        user_id,
        encrypted_envelope=pending_envelope,
        first_used_slot=matched_slot,
        recovery_hashes=list(codes_bundle.digests),
        now=now,
    )
    if not activated:
        raise HTTPException(status_code=404, detail="User not found")

    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.MFA_ENABLED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        metadata={"method": "totp", "recovery_codes_issued": len(codes_bundle.plaintext_codes)},
        now=now,
    )
    return MfaEnableResponse(
        message="Two-factor authentication enabled successfully.",
        enabled=True,
        recovery_codes=list(codes_bundle.plaintext_codes),
    )


@router.post("/disable", response_model=MfaDisableResponse)
def disable_mfa(
    data: MfaReauthActionSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Disable TOTP MFA after step-up credential re-verification."""
    user_id = str(current_user["_id"])
    cfg = _resolve_cfg(request)
    _enforce_mfa_rate_limit(request, user_id=user_id, cfg=cfg)

    if not current_user.get("mfa_enabled"):
        raise HTTPException(status_code=400, detail="MFA is not currently enabled.")

    now = datetime.now(timezone.utc)
    _verify_step_up_reauth(user=current_user, data=data, cfg=cfg, now=now)

    db = _resolve_active_db()
    MongoMfaRepository(db).disable_totp(user_id, now=now)
    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.MFA_DISABLED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        now=now,
    )
    return MfaDisableResponse(message="Two-factor authentication disabled.", enabled=False)


@router.post("/recovery-codes/regenerate", response_model=MfaRecoveryCodesResponse)
def regenerate_recovery_codes(
    data: MfaReauthActionSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Issue a fresh batch of 8 single-use recovery codes and invalidate all previous ones."""
    user_id = str(current_user["_id"])
    cfg = _resolve_cfg(request)
    _enforce_mfa_rate_limit(request, user_id=user_id, cfg=cfg)

    if not current_user.get("mfa_enabled"):
        raise HTTPException(status_code=400, detail="Enable MFA before regenerating recovery codes.")

    now = datetime.now(timezone.utc)
    _verify_step_up_reauth(user=current_user, data=data, cfg=cfg, now=now)

    bundle = generate_recovery_code_set(user_id=user_id, pepper=cfg.OTP_PEPPER, count=8)
    db = _resolve_active_db()
    MongoMfaRepository(db).replace_recovery_hashes(user_id, list(bundle.digests), now=now)
    return MfaRecoveryCodesResponse(
        message="New recovery codes generated. Previous codes are no longer valid.",
        recovery_codes=list(bundle.plaintext_codes),
        count=len(bundle.plaintext_codes),
    )
