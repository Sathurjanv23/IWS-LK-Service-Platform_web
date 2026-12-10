"""WebAuthn passkey registration and credential management endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.api.standards import (
    PasskeyDeleteResponse,
    PasskeyItemResponse,
    PasskeyListResponse,
    PasskeyRegisterOptionsResponse,
    PasskeyRegisterVerifyResponse,
)
from app.core.settings import EnterpriseSettings
from app.database import db_manager as default_db_manager
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.database.repositories.rate_limit_repository import MongoAuthRateLimiter
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.security.audit_logger import record_auth_event
from app.infrastructure.security.webauthn_service import PasskeyCeremonyService
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.oauth_domain import ensure_unlink_keeps_auth_factor
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.schemas.user_schema import PasskeyRegisterOptionsSchema, PasskeyRegisterVerifySchema
from app.shared.errors import AuthenticationError, DuplicateResourceError, RateLimitError, ValidationError
from app.utils import auth as auth_utils
from app.utils.auth import get_current_user
from fastapi import APIRouter, Depends, HTTPException, Request

router = APIRouter(prefix="/passkeys", tags=["Passkeys"])


def _resolve_active_db() -> Any:
    db_obj = getattr(auth_utils.users_collection, "database", None)
    if db_obj is not None:
        return db_obj
    return default_db_manager.get_database()


def _resolve_cfg(request: Request) -> EnterpriseSettings:
    return auth_utils._resolve_auth_settings(request)


def _client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _enforce_passkey_limit(request: Request, *, cfg: EnterpriseSettings, db: Any, subject: str = "") -> None:
    rl = cfg.rate_limits
    checks = [(RateLimitPolicy("passkey_ip", rl.passkey_per_ip, rl.window_seconds), _client_ip(request))]
    if subject:
        checks.append((RateLimitPolicy("mfa_user", rl.mfa_per_user, rl.window_seconds), subject))
    try:
        AuthRateLimitService(MongoAuthRateLimiter(db)).enforce(checks)
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc


def _to_item_response(entity: PasskeyCredentialEntity) -> PasskeyItemResponse:
    return PasskeyItemResponse(
        credential_id=entity.credential_id,
        device_name=entity.device_name,
        transports=list(entity.transports),
        backup_eligible=entity.backup_eligible,
        backup_state=entity.backup_state,
        created_at=entity.created_at,
        last_used_at=entity.last_used_at,
    )


@router.get("", response_model=PasskeyListResponse)
def list_my_passkeys(current_user: dict = Depends(get_current_user)):
    """List active passkeys belonging strictly to the authenticated caller."""
    creds = MongoPasskeyRepository(_resolve_active_db()).list_active_for_user(str(current_user["_id"]))
    items = [_to_item_response(item) for item in creds]
    return PasskeyListResponse(passkeys=items, total=len(items))


@router.post("/register/options", response_model=PasskeyRegisterOptionsResponse)
def begin_passkey_registration(
    data: PasskeyRegisterOptionsSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Generate WebAuthn creation options and store a single-use server challenge."""
    cfg = _resolve_cfg(request)
    db = _resolve_active_db()
    user_id = str(current_user["_id"])
    _enforce_passkey_limit(request, cfg=cfg, db=db, subject=user_id)

    repo = MongoPasskeyRepository(db)
    existing = repo.list_active_for_user(user_id)
    display = (
        f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()
        or str(current_user.get("name") or current_user.get("email") or "User")
    )
    options_dict, challenge_b64 = PasskeyCeremonyService().begin_registration(
        user_id=user_id,
        email=str(current_user.get("email") or ""),
        display_name=display,
        existing_credentials=existing,
        cfg=cfg,
    )
    issued = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER).issue_secret_token(
        purpose=AuthTokenPurpose.WEBAUTHN_REGISTER,
        destination=str(current_user.get("email") or ""),
        user_id=user_id,
        ttl_minutes=5,
        metadata={
            "challenge_b64": challenge_b64,
            "device_name": (data.device_name or "").strip()[:80] or "Passkey",
        },
    )
    return PasskeyRegisterOptionsResponse(
        challenge_token=issued.plaintext_value,
        options=options_dict,
    )


@router.post("/register/verify", response_model=PasskeyRegisterVerifyResponse)
def complete_passkey_registration(
    data: PasskeyRegisterVerifySchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Verify signed WebAuthn attestation response and persist user-owned passkey."""
    cfg = _resolve_cfg(request)
    db = _resolve_active_db()
    user_id = str(current_user["_id"])
    _enforce_passkey_limit(request, cfg=cfg, db=db, subject=user_id)

    token_svc = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER)
    try:
        consumed = token_svc.consume_secret_token(
            purpose=AuthTokenPurpose.WEBAUTHN_REGISTER,
            raw_value=data.challenge_token.strip(),
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    if consumed.user_id != user_id:
        raise HTTPException(status_code=403, detail="Passkey challenge does not belong to caller.")

    challenge_b64 = str(consumed.metadata.get("challenge_b64") or "")
    device_name = (
        (data.device_name or "").strip()
        or str(consumed.metadata.get("device_name") or "Passkey")
    )
    now = datetime.now(timezone.utc)
    try:
        entity = PasskeyCeremonyService().complete_registration(
            credential_payload=data.credential,
            expected_challenge_b64=challenge_b64,
            user_id=user_id,
            device_name=device_name,
            cfg=cfg,
            now=now,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    try:
        saved = MongoPasskeyRepository(db).create_credential(entity)
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=409, detail="Passkey credential is already registered.") from exc

    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.PASSKEY_REGISTERED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        metadata={"device_name": saved.device_name, "backup_eligible": saved.backup_eligible},
        now=now,
    )
    return PasskeyRegisterVerifyResponse(
        message="Passkey registered successfully.",
        passkey=_to_item_response(saved),
    )


@router.delete("/{credential_id}", response_model=PasskeyDeleteResponse)
def remove_my_passkey(
    credential_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Revoke a caller-owned passkey while preventing removal of sole authentication factor."""
    db = _resolve_active_db()
    user_id = str(current_user["_id"])
    repo = MongoPasskeyRepository(db)
    active = repo.list_active_for_user(user_id)
    if not any(item.credential_id == credential_id for item in active):
        raise HTTPException(status_code=404, detail="Passkey not found.")

    remaining_after = len(active) - 1
    try:
        ensure_unlink_keeps_auth_factor(
            current_user,
            provider="",
            active_passkey_count=remaining_after,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    now = datetime.now(timezone.utc)
    if not repo.revoke_for_user(credential_id, user_id=user_id, now=now):
        raise HTTPException(status_code=404, detail="Passkey not found.")

    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.PASSKEY_REMOVED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        now=now,
    )
    return PasskeyDeleteResponse(
        message="Passkey removed successfully.",
        credential_id=credential_id,
    )
