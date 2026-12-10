"""Enterprise API contract standards: typed schemas, pagination bounds, UTC serialization."""

from datetime import datetime, timezone
from typing import Any, Dict, Generic, List, Optional, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")
MAX_PAGE_SIZE = 100


def serialize_utc_datetime(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class PaginationQuery:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="1-based page number"),
        page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE, description="Items per page (max 100)"),
    ) -> None:
        self.page = page
        self.page_size = page_size


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    meta: PaginationMeta


class SafeUserResponse(BaseModel):
    """Explicit public/self user schema preventing accidental secret/hash exposure."""

    model_config = ConfigDict(extra="ignore")

    id: str
    email: str
    first_name: str = ""
    last_name: str = ""
    role: str = "CLIENT"
    status: str = "Active"
    district: str = ""
    town: str = ""
    phone: str = ""
    bio: str = ""
    avatar_url: str = ""
    email_verified: bool = False


class TaskSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    description: str = ""
    category: str
    district: str
    town: str = ""
    budget_lkr: float = Field(0.0, ge=0.0)
    urgency: str = "MEDIUM"
    status: str = "OPEN"
    client_id: str
    assigned_worker_id: Optional[str] = None


class ActiveSessionResponse(BaseModel):
    """Sanitized active session metadata never exposing digests or raw tokens."""

    model_config = ConfigDict(extra="ignore")

    session_id: str
    device_label: str
    ip_prefix: str
    amr: List[str] = Field(default_factory=list)
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool = False


class ActiveSessionsResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sessions: List[ActiveSessionResponse]
    total: int


class RefreshSessionResponse(BaseModel):
    """Typed single-use refresh rotation payload never exposing raw refresh secrets."""

    model_config = ConfigDict(extra="ignore")

    access_token: str
    token: str
    token_type: str
    expires_in: int
    session_id: str


class LogoutResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    revoked: bool


class LogoutAllResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    revoked_count: int
    kept_current: bool


class RevokeSessionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    session_id: str
    is_current: bool


class SecurityActivityEventResponse(BaseModel):
    """Sanitized self-service authentication audit item."""

    model_config = ConfigDict(extra="ignore")

    event_id: str
    event_type: str
    outcome: str
    device_label: str
    ip_prefix: str
    created_at: datetime


class SecurityActivityResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    events: List[SecurityActivityEventResponse]
    total: int


class MfaStatusResponse(BaseModel):
    """Non-sensitive MFA enrollment summary."""

    model_config = ConfigDict(extra="ignore")

    enabled: bool
    totp_configured: bool
    pending_setup: bool
    recovery_codes_remaining: int
    passkey_count: int
    mfa_enrolled_at: Optional[datetime] = None


class TotpSetupResponse(BaseModel):
    """One-time TOTP provisioning bundle with local inline SVG QR."""

    model_config = ConfigDict(extra="ignore")

    otpauth_uri: str
    qr_svg: str
    manual_entry: str


class MfaEnableResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    enabled: bool
    recovery_codes: List[str]


class MfaRecoveryCodesResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    recovery_codes: List[str]
    count: int


class MfaDisableResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    enabled: bool


class MfaChallengeVerifyResponse(BaseModel):
    """Session issuance response returned after completing MFA verification."""

    model_config = ConfigDict(extra="ignore")

    message: str
    access_token: str
    token: str
    token_type: str
    expires_in: int
    session_id: str
    user: Dict[str, Any]


class PasskeyItemResponse(BaseModel):
    """Safe passkey credential summary for user security settings."""

    model_config = ConfigDict(extra="ignore")

    credential_id: str
    device_name: str
    transports: List[str] = Field(default_factory=list)
    backup_eligible: bool = False
    backup_state: bool = False
    created_at: datetime
    last_used_at: Optional[datetime] = None


class PasskeyListResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    passkeys: List[PasskeyItemResponse]
    total: int


class PasskeyRegisterOptionsResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    challenge_token: str
    options: Dict[str, Any]


class PasskeyRegisterVerifyResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    passkey: PasskeyItemResponse


class PasskeyDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    credential_id: str


class PasskeyRenameResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    passkey: PasskeyItemResponse


class PasskeyLoginOptionsResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    challenge_token: str
    options: Dict[str, Any]


class PasskeyLoginVerifyResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    access_token: str
    token: str
    token_type: str
    expires_in: int
    session_id: str
    user: Dict[str, Any]


class AuthMessageResponse(BaseModel):
    """Generic message response preserving anti-enumeration recovery and action contracts."""

    model_config = ConfigDict(extra="ignore")

    message: str


class ChangePasswordResponse(BaseModel):
    """Authenticated credential update confirmation with invalidated session count."""

    model_config = ConfigDict(extra="ignore")

    message: str
    revoked_sessions: int = 0
