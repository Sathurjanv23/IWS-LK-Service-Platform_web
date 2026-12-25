"""WebAuthn passkey registration and credential management endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.api.standards import (
    PasskeyDeleteResponse,
    PasskeyItemResponse,
    PasskeyListResponse,
    PasskeyLoginOptionsResponse,
    PasskeyLoginVerifyResponse,
    PasskeyRegisterOptionsResponse,
    PasskeyRegisterVerifyResponse,
    PasskeyRenameResponse,
)
from app.core.settings import EnterpriseSettings
from app.database import db_manager as default_db_manager
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.infrastructure.database.repositories.rate_limit_repository import MongoAuthRateLimiter
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.security.audit_logger import record_auth_event
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.infrastructure.security.mfa_challenge_store import MfaChallengeStore
from app.infrastructure.security.session_issuer import issue_login_session
from app.infrastructure.security.webauthn_service import PasskeyCeremonyService
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.oauth_domain import ensure_unlink_keeps_auth_factor
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.schemas.user_schema import (
    PasskeyLoginOptionsSchema,
    PasskeyLoginVerifySchema,
    PasskeyRegisterOptionsSchema,
    PasskeyRegisterVerifySchema,
    PasskeyRenameSchema,
)
from app.shared.errors import AuthenticationError, DuplicateResourceError, RateLimitError, ValidationError
from app.utils import auth as auth_utils
from app.utils.auth import get_current_user, require_recent_auth
from app.utils.helpers import serialize_user
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response

router = APIRouter(prefix="/passkeys", tags=["Passkeys"])
_ADMIN_ROLE_SET = frozenset({"ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"})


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
    current_user: dict = Depends(require_recent_auth()),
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


@router.patch("/{credential_id}", response_model=PasskeyRenameResponse)
def rename_my_passkey(
    credential_id: str,
    data: PasskeyRenameSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Rename a caller-owned passkey label."""
    db = _resolve_active_db()
    user_id = str(current_user["_id"])
    now = datetime.now(timezone.utc)
    updated = MongoPasskeyRepository(db).rename_for_user(
        credential_id,
        user_id=user_id,
        device_name=data.device_name,
        now=now,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Passkey not found.")

    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.PASSKEY_RENAMED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        metadata={"device_name": updated.device_name},
        now=now,
    )
    return PasskeyRenameResponse(
        message="Passkey updated successfully.",
        passkey=_to_item_response(updated),
    )


@router.post("/login/options", response_model=PasskeyLoginOptionsResponse)
def begin_passkey_login(
    request: Request,
    data: PasskeyLoginOptionsSchema | None = Body(default=None),
):
    """Generate WebAuthn assertion options for discoverable login or step-up MFA completion."""
    cfg = _resolve_cfg(request)
    db = _resolve_active_db()
    _enforce_passkey_limit(request, cfg=cfg, db=db)

    payload = data or PasskeyLoginOptionsSchema()
    metadata: dict[str, Any] = {}
    allow_credentials: list[PasskeyCredentialEntity] = []
    token_user_id: str | None = None
    destination = "passkey-login"

    if payload.mfa_token:
        try:
            decoded = AccessTokenService(cfg.auth).verify_token(
                payload.mfa_token.strip(),
                expected_use=TokenUse.MFA_CHALLENGE,
            )
            MfaChallengeStore(db).assert_active(
                jti=decoded.token_id,
                user_id=decoded.subject,
                expires_at=decoded.expires_at,
            )
        except AuthenticationError as exc:
            raise HTTPException(status_code=401, detail=exc.message) from exc

        _enforce_passkey_limit(request, cfg=cfg, db=db, subject=decoded.subject)
        allow_credentials = MongoPasskeyRepository(db).list_active_for_user(decoded.subject)
        if not allow_credentials:
            raise HTTPException(status_code=400, detail="No active passkeys registered for this account.")

        metadata["mfa_subject"] = decoded.subject
        token_user_id = decoded.subject
        destination = decoded.email or "mfa-passkey"
    elif payload.email:
        normalized_email = str(payload.email).strip().lower()
        metadata["expected_email"] = normalized_email
        destination = normalized_email

    options_dict, challenge_b64 = PasskeyCeremonyService().begin_authentication(
        allow_credentials=allow_credentials,
        cfg=cfg,
    )
    metadata["challenge_b64"] = challenge_b64
    issued = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER).issue_secret_token(
        purpose=AuthTokenPurpose.WEBAUTHN_ASSERT,
        destination=destination,
        user_id=token_user_id,
        ttl_minutes=5,
        metadata=metadata,
    )
    return PasskeyLoginOptionsResponse(
        challenge_token=issued.plaintext_value,
        options=options_dict,
    )


@router.post("/login/verify", response_model=PasskeyLoginVerifyResponse)
def complete_passkey_login(
    data: PasskeyLoginVerifySchema,
    request: Request,
    response: Response,
):
    """Verify WebAuthn assertion signature, advance counter atomically, and issue session."""
    cfg = _resolve_cfg(request)
    db = _resolve_active_db()
    _enforce_passkey_limit(request, cfg=cfg, db=db)

    token_svc = AuthTokenService(MongoAuthTokenRepository(db), pepper=cfg.OTP_PEPPER)
    try:
        consumed = token_svc.consume_secret_token(
            purpose=AuthTokenPurpose.WEBAUTHN_ASSERT,
            raw_value=data.challenge_token.strip(),
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc

    mfa_subject = str(consumed.metadata.get("mfa_subject") or "").strip()
    decoded_mfa = None
    now = datetime.now(timezone.utc)
    challenge_store = MfaChallengeStore(db)
    if mfa_subject or data.mfa_token:
        if not (mfa_subject and data.mfa_token):
            raise HTTPException(status_code=401, detail="Passkey MFA challenge binding mismatch.")
        try:
            decoded_mfa = AccessTokenService(cfg.auth).verify_token(
                data.mfa_token.strip(),
                expected_use=TokenUse.MFA_CHALLENGE,
            )
            if decoded_mfa.subject != mfa_subject:
                raise HTTPException(status_code=401, detail="Passkey MFA challenge subject mismatch.")
            challenge_store.assert_active(
                jti=decoded_mfa.token_id,
                user_id=decoded_mfa.subject,
                expires_at=decoded_mfa.expires_at,
                now=now,
            )
        except AuthenticationError as exc:
            raise HTTPException(status_code=401, detail=exc.message) from exc

    cred_id = str(data.credential.get("id") or data.credential.get("rawId") or "").strip()
    repo = MongoPasskeyRepository(db)
    stored = repo.get_active_by_credential_id(cred_id)
    fail_event = (
        AuthAuditEventType.MFA_CHALLENGE_FAILED
        if decoded_mfa is not None
        else AuthAuditEventType.LOGIN_FAILED
    )

    if stored is None:
        if decoded_mfa is not None:
            challenge_store.record_failed_attempt(
                jti=decoded_mfa.token_id,
                user_id=decoded_mfa.subject,
                expires_at=decoded_mfa.expires_at,
                now=now,
            )
        record_auth_event(
            db=db,
            event_type=fail_event,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=decoded_mfa.subject if decoded_mfa is not None else None,
            metadata={"method": "webauthn", "reason": "unknown_credential"},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Invalid or revoked passkey credential.")

    if decoded_mfa is not None and stored.user_id != decoded_mfa.subject:
        challenge_store.record_failed_attempt(
            jti=decoded_mfa.token_id,
            user_id=decoded_mfa.subject,
            expires_at=decoded_mfa.expires_at,
            now=now,
        )
        record_auth_event(
            db=db,
            event_type=fail_event,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=decoded_mfa.subject,
            metadata={"method": "webauthn", "reason": "credential_owner_mismatch"},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Passkey does not belong to challenged account.")

    if not ObjectId.is_valid(stored.user_id):
        raise HTTPException(status_code=401, detail="Invalid passkey account reference.")
    try:
        user_oid = ObjectId(stored.user_id)
    except InvalidId as exc:
        raise HTTPException(status_code=401, detail="Invalid passkey account reference.") from exc

    user = auth_utils.users_collection.find_one({"_id": user_oid})
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")

    expected_email = str(consumed.metadata.get("expected_email") or "").strip().lower()
    user_norm_email = str(user.get("normalized_email") or user.get("email") or "").strip().lower()
    if expected_email and user_norm_email != expected_email:
        record_auth_event(
            db=db,
            event_type=fail_event,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=stored.user_id,
            email=str(user.get("email") or ""),
            metadata={"method": "webauthn", "reason": "email_mismatch"},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Passkey does not match requested account.")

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

    raw_role = str(user.get("role") or "CLIENT").upper()
    if decoded_mfa is None and raw_role in _ADMIN_ROLE_SET:
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.LOGIN_FAILED,
            outcome=AuthAuditOutcome.BLOCKED,
            request=request,
            user_id=stored.user_id,
            actor_role=raw_role,
            email=str(user.get("email") or ""),
            metadata={"method": "webauthn", "reason": "admin_portal_required"},
            now=now,
        )
        raise HTTPException(status_code=403, detail="Administrator sign-in must use the admin login portal.")

    challenge_b64 = str(consumed.metadata.get("challenge_b64") or "")
    try:
        new_sign_count = PasskeyCeremonyService().complete_authentication(
            credential_payload=data.credential,
            expected_challenge_b64=challenge_b64,
            stored_credential=stored,
            cfg=cfg,
        )
        updated = repo.record_assertion_use(
            stored.credential_id,
            previous_sign_count=stored.sign_count,
            new_sign_count=new_sign_count,
            now=now,
        )
    except (AuthenticationError, ValidationError) as exc:
        if decoded_mfa is not None:
            challenge_store.record_failed_attempt(
                jti=decoded_mfa.token_id,
                user_id=decoded_mfa.subject,
                expires_at=decoded_mfa.expires_at,
                now=now,
            )
        record_auth_event(
            db=db,
            event_type=fail_event,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=stored.user_id,
            actor_role=raw_role,
            email=str(user.get("email") or ""),
            metadata={"method": "webauthn"},
            now=now,
        )
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if not updated:
        if decoded_mfa is not None:
            challenge_store.record_failed_attempt(
                jti=decoded_mfa.token_id,
                user_id=decoded_mfa.subject,
                expires_at=decoded_mfa.expires_at,
                now=now,
            )
        record_auth_event(
            db=db,
            event_type=fail_event,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=stored.user_id,
            actor_role=raw_role,
            email=str(user.get("email") or ""),
            metadata={"method": "webauthn", "reason": "counter_race"},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Passkey assertion rejected due to state change.")

    if decoded_mfa is not None and not challenge_store.consume_single_use(
        jti=decoded_mfa.token_id,
        user_id=decoded_mfa.subject,
        now=now,
    ):
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.MFA_CHALLENGE_FAILED,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=decoded_mfa.subject,
            actor_role=raw_role,
            email=str(user.get("email") or ""),
            metadata={"method": "webauthn", "reason": "challenge_already_used"},
            now=now,
        )
        raise HTTPException(
            status_code=401,
            detail="Authentication challenge has expired or already been used.",
        )

    is_admin = bool(
        decoded_mfa is not None and (decoded_mfa.role.upper() in _ADMIN_ROLE_SET or raw_role in _ADMIN_ROLE_SET)
    )
    effective_role = "ADMIN" if is_admin else str(user.get("role") or "CLIENT")
    final_amr = (
        tuple(dict.fromkeys([*decoded_mfa.amr, "mfa", "webauthn"]))
        if decoded_mfa is not None
        else ("webauthn",)
    )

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

    return PasskeyLoginVerifyResponse(
        message="Passkey authentication successful",
        access_token=issued.access_token,
        token=issued.access_token,
        token_type=issued.scheme,
        expires_in=issued.expires_in,
        session_id=issued.session_id,
        user=user_payload,
    )
