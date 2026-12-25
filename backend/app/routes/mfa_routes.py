"""Authenticated MFA enrollment, status, disable, and recovery-code endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from app.api.standards import (
    MfaChallengeVerifyResponse,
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
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.infrastructure.security.mfa_challenge_store import MfaChallengeStore
from app.infrastructure.security.session_issuer import AuthScheme, issue_login_session
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.modules.identity.recovery_codes import (
    digest_recovery_code,
    generate_recovery_code_set,
)
from app.schemas.user_schema import (
    MfaChallengeVerifySchema,
    MfaReauthActionSchema,
    TotpConfirmSchema,
)
from app.shared.errors import AuthenticationError, RateLimitError, ValidationError
from app.utils import auth as auth_utils
from app.utils.auth import get_current_user, verify_password_with_rehash
from app.utils.helpers import serialize_user
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Request, Response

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


_ADMIN_ROLE_SET = frozenset({"ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"})


def _client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def available_mfa_methods(user: dict[str, Any], db: Any) -> List[str]:
    """List enabled second-factor verification mechanisms available for challenge UI."""
    methods: List[str] = []
    if user.get("mfa_totp_envelope"):
        methods.append("totp")
    if list(user.get("mfa_recovery_hashes") or []):
        methods.append("recovery")
    if db is not None and user.get("_id") is not None:
        if db["webauthn_credentials"].count_documents({"user_id": str(user["_id"]), "revoked_at": None}) > 0:
            methods.append("passkey")
    return methods


def issue_mfa_challenge_payload(
    *,
    user: dict[str, Any],
    role: str,
    cfg: EnterpriseSettings,
    db: Any,
    amr: Tuple[str, ...] = ("pwd",),
) -> Dict[str, Any]:
    """Build partial authentication challenge payload without issuing session cookies or tokens."""
    token_svc = AccessTokenService(cfg.auth)
    challenge_tok = token_svc.create_mfa_challenge_token(
        user_id=str(user["_id"]),
        email=str(user.get("email") or ""),
        role=role,
        amr=amr,
    )
    if db is not None:
        decoded = token_svc.verify_token(challenge_tok, expected_use=TokenUse.MFA_CHALLENGE)
        MfaChallengeStore(db).register_challenge(
            jti=decoded.token_id,
            user_id=decoded.subject,
            expires_at=decoded.expires_at,
        )
    return {
        "message": "Multi-factor authentication verification required.",
        "mfa_required": True,
        "mfa_token": challenge_tok,
        "token_type": AuthScheme.BEARER.value,
        "expires_in": cfg.MFA_CHALLENGE_EXPIRE_MINUTES * 60,
        "methods": available_mfa_methods(user, db),
    }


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


@router.post("/verify", response_model=MfaChallengeVerifyResponse)
def verify_mfa_login_challenge(
    data: MfaChallengeVerifySchema,
    request: Request,
    response: Response,
):
    """Complete a partial MFA login challenge via TOTP or single-use recovery code."""
    cfg = _resolve_cfg(request)
    try:
        decoded = AccessTokenService(cfg.auth).verify_token(
            data.mfa_token.strip(),
            expected_use=TokenUse.MFA_CHALLENGE,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc

    db = _resolve_active_db()
    rl = cfg.rate_limits
    try:
        AuthRateLimitService(MongoAuthRateLimiter(db)).enforce(
            [
                (RateLimitPolicy("mfa_verify_user", rl.mfa_per_user, rl.window_seconds), decoded.subject),
                (RateLimitPolicy("mfa_verify_ip", rl.login_per_ip, rl.window_seconds), _client_ip(request)),
            ]
        )
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    if not ObjectId.is_valid(decoded.subject):
        raise HTTPException(status_code=401, detail="Invalid authentication challenge.")
    try:
        user_oid = ObjectId(decoded.subject)
    except InvalidId as exc:
        raise HTTPException(status_code=401, detail="Invalid authentication challenge.") from exc

    user = auth_utils.users_collection.find_one({"_id": user_oid})
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")

    status_value = str(user.get("status") or "")
    if status_value == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if status_value == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")
    if not user.get("mfa_enabled"):
        raise HTTPException(status_code=400, detail="MFA is not enabled on this account.")

    now = datetime.now(timezone.utc)
    challenge_store = MfaChallengeStore(db)
    try:
        challenge_store.assert_active(
            jti=decoded.token_id,
            user_id=decoded.subject,
            expires_at=decoded.expires_at,
            now=now,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc
    raw_code = (data.code or "").strip()
    compact_digits = "".join(ch for ch in raw_code if ch not in (" ", "-"))
    requested_method = (data.method or "").strip().lower()
    use_totp = (
        requested_method != "recovery"
        and compact_digits.isdigit()
        and len(compact_digits) == 6
    )

    mfa_repo = MongoMfaRepository(db)
    verified = False
    method_label = "totp"

    if use_totp:
        envelope = str(user.get("mfa_totp_envelope") or "").strip()
        if envelope:
            try:
                slot = TotpService(cfg.MFA_ENCRYPTION_KEY).verify_matching_slot(
                    user_id=decoded.subject,
                    encrypted_envelope=envelope,
                    raw_code=raw_code,
                    used_slots=list(user.get("mfa_used_totp_slots") or ()),
                    now=now,
                )
            except ValidationError:
                slot = None
            if slot is not None and mfa_repo.claim_totp_slot(decoded.subject, slot, now=now):
                verified = True
    else:
        method_label = "recovery"
        try:
            digest = digest_recovery_code(
                user_id=decoded.subject,
                raw_code=raw_code,
                pepper=cfg.OTP_PEPPER,
            )
            verified = mfa_repo.consume_recovery_hash(decoded.subject, digest, now=now)
        except ValidationError:
            verified = False

    if not verified:
        exhausted = challenge_store.record_failed_attempt(
            jti=decoded.token_id,
            user_id=decoded.subject,
            expires_at=decoded.expires_at,
            now=now,
        )
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.MFA_CHALLENGE_FAILED,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=decoded.subject,
            actor_role=decoded.role,
            email=str(user.get("email") or ""),
            metadata={"method": method_label, "challenge_exhausted": exhausted},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Invalid MFA verification code.")

    if not challenge_store.consume_single_use(
        jti=decoded.token_id,
        user_id=decoded.subject,
        now=now,
    ):
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.MFA_CHALLENGE_FAILED,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=decoded.subject,
            actor_role=decoded.role,
            email=str(user.get("email") or ""),
            metadata={"method": method_label, "reason": "challenge_already_used"},
            now=now,
        )
        raise HTTPException(
            status_code=401,
            detail="Authentication challenge has expired or already been used.",
        )

    is_admin = decoded.role.upper() in _ADMIN_ROLE_SET or (
        str(user.get("role") or "").upper() in _ADMIN_ROLE_SET
    )
    effective_role = "ADMIN" if is_admin else str(user.get("role") or "CLIENT")
    final_amr = tuple(dict.fromkeys([*decoded.amr, "mfa", method_label]))

    issued = issue_login_session(
        request,
        response,
        user=user,
        role=effective_role,
        cfg=cfg,
        db=db,
        amr=final_amr,
    )
    user_payload = serialize_user(user)
    if is_admin:
        admin_role = str(user.get("admin_role") or user.get("role") or "ADMIN").upper()
        user_payload["admin_role"] = admin_role
        from app.database import audit_collection

        audit_collection.insert_one(
            {
                "admin_id": str(user["_id"]),
                "action": "ADMIN_LOGIN_SUCCESS",
                "email": str(user.get("email") or ""),
                "role": admin_role,
                "session_id": issued.session_id,
                "created_at": now,
            }
        )

    return MfaChallengeVerifyResponse(
        message="Multi-factor verification successful",
        access_token=issued.access_token,
        token=issued.access_token,
        token_type=issued.scheme,
        expires_in=issued.expires_in,
        session_id=issued.session_id,
        user=user_payload,
    )
