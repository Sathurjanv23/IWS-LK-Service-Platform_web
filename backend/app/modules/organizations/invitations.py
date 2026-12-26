"""Pure organization invitation domain model, HMAC-SHA256 tokens, resend/expiry guards, and delivery port."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Protocol, Sequence

from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.membership import MemberRole, parse_member_role
from app.shared.errors import (
    AuthorizationError,
    DomainRuleError,
    DuplicateResourceError,
    InvalidStateTransitionError,
    RateLimitError,
    ValidationError,
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEFAULT_INVITE_TTL_HOURS: int = 72
DEFAULT_MAX_RESENDS: int = 5
DEFAULT_RESEND_COOLDOWN_SECONDS: int = 60


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_invite_email(email: str) -> str:
    """Validate and normalize an invited email address."""
    cleaned = (email or "").strip().lower()
    if len(cleaned) < 5 or len(cleaned) > 254 or not _EMAIL_RE.fullmatch(cleaned):
        raise ValidationError("Valid invitation email address is required")
    return cleaned


def generate_invite_token(num_bytes: int = 32) -> str:
    """Generate a high-entropy CSPRNG opaque invitation token."""
    if num_bytes < 24:
        raise ValidationError("Invitation token entropy must be at least 24 bytes")
    return secrets.token_urlsafe(num_bytes)


def hash_invite_token(*, raw_token: str, pepper: str) -> str:
    """Compute non-reversible HMAC-SHA256 digest of a raw invitation token."""
    cleaned_raw = (raw_token or "").strip()
    cleaned_pepper = (pepper or "").strip()
    if len(cleaned_raw) < 16 or len(cleaned_pepper) < 16:
        raise ValidationError("Valid invitation token and cryptographic pepper are required")
    message = f"org_invite_v1:{cleaned_raw}".encode("utf-8")
    return hmac.new(cleaned_pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()


class InvitationStatus(str, Enum):
    """Lifecycle states for an organization invitation."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REVOKED = "revoked"
    EXPIRED = "expired"


def parse_invitation_status(raw_status: InvitationStatus | str) -> InvitationStatus:
    if isinstance(raw_status, InvitationStatus):
        return raw_status
    normalized = (str(raw_status) or "").strip().lower()
    try:
        return InvitationStatus(normalized)
    except ValueError as exc:
        raise ValidationError(f"Unsupported invitation status '{raw_status}'") from exc


@dataclass(frozen=True)
class OrganizationInviteEntity:
    """Immutable hashed invitation record bound to a specific organization and normalized email."""

    invite_id: str
    organization_id: str
    invited_email: str
    role: MemberRole
    token_hash: str
    status: InvitationStatus
    invited_by_user_id: str
    created_at: datetime
    expires_at: datetime
    updated_at: datetime
    last_sent_at: datetime
    resend_count: int = 0
    max_resends: int = DEFAULT_MAX_RESENDS
    accepted_at: datetime | None = None
    accepted_by_user_id: str | None = None
    rejected_at: datetime | None = None
    revoked_at: datetime | None = None
    revoked_by_user_id: str | None = None
    version: int = 1

    def __post_init__(self) -> None:
        for field_name in ("invite_id", "organization_id", "token_hash", "invited_by_user_id"):
            val = (getattr(self, field_name) or "").strip()
            if not val:
                raise ValidationError(f"{field_name} is required")
            object.__setattr__(self, field_name, val)
        if len(self.token_hash) < 32:
            raise ValidationError("token_hash must store a cryptographic digest, not a plaintext token")
        object.__setattr__(self, "invited_email", normalize_invite_email(self.invited_email))
        role = parse_member_role(self.role)
        if role == MemberRole.OWNER:
            raise DomainRuleError(
                "Organization invitations cannot grant OWNER directly; use explicit ownership transfer",
                code="invite_owner_forbidden",
            )
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "status", parse_invitation_status(self.status))
        created = _utc(self.created_at)
        expires = _utc(self.expires_at)
        if expires <= created:
            raise ValidationError("Invitation expires_at must be later than created_at")
        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "expires_at", expires)
        object.__setattr__(self, "updated_at", _utc(self.updated_at))
        object.__setattr__(self, "last_sent_at", _utc(self.last_sent_at))
        if self.resend_count < 0 or self.max_resends < 0:
            raise ValidationError("Resend counters must be non-negative")
        if self.version < 1:
            raise ValidationError("version must be >= 1")

    def is_expired_at(self, now: datetime) -> bool:
        return _utc(now) >= self.expires_at

    def ensure_actionable(self, *, now: datetime) -> None:
        if self.status != InvitationStatus.PENDING:
            raise InvalidStateTransitionError(
                f"Invitation '{self.invite_id}' is '{self.status.value}' and cannot be acted upon",
                code="invite_not_pending",
            )
        if self.is_expired_at(now):
            raise DomainRuleError(
                "Organization invitation has expired",
                code="invite_expired",
            )

    def ensure_recipient_matches(self, *, actor_email: str) -> None:
        normalized_actor = normalize_invite_email(actor_email)
        if normalized_actor != self.invited_email:
            raise AuthorizationError(
                "Authenticated user email does not match this organization invitation recipient",
                code="invite_recipient_mismatch",
            )

    def resend(
        self,
        *,
        new_token_hash: str,
        now: datetime,
        ttl_hours: int = DEFAULT_INVITE_TTL_HOURS,
        cooldown_seconds: int = DEFAULT_RESEND_COOLDOWN_SECONDS,
    ) -> OrganizationInviteEntity:
        if self.status not in (InvitationStatus.PENDING, InvitationStatus.EXPIRED):
            raise InvalidStateTransitionError(
                f"Cannot resend invitation in '{self.status.value}' state",
                code="invalid_invite_transition",
            )
        if self.resend_count >= self.max_resends:
            raise RateLimitError(
                f"Invitation resend limit ({self.max_resends}) reached",
                retry_after_seconds=3600,
                code="invite_resend_limit_exceeded",
            )
        ts = _utc(now)
        elapsed = (ts - self.last_sent_at).total_seconds()
        if self.status == InvitationStatus.PENDING and elapsed < cooldown_seconds:
            remaining = max(1, int(cooldown_seconds - elapsed))
            raise RateLimitError(
                "Please wait before resending this organization invitation",
                retry_after_seconds=remaining,
                code="invite_resend_cooldown",
            )
        if ttl_hours < 1 or ttl_hours > 720:
            raise ValidationError("ttl_hours must be between 1 and 720")
        return replace(
            self,
            token_hash=new_token_hash.strip(),
            status=InvitationStatus.PENDING,
            expires_at=ts + timedelta(hours=ttl_hours),
            last_sent_at=ts,
            updated_at=ts,
            resend_count=self.resend_count + 1,
            version=self.version + 1,
        )

    def accept(
        self,
        *,
        actor_user_id: str,
        actor_email: str,
        now: datetime,
        organization: OrganizationEntity,
    ) -> OrganizationInviteEntity:
        organization.ensure_active_for_mutation()
        if organization.organization_id != self.organization_id:
            raise AuthorizationError("Invitation does not belong to target organization", code="cross_tenant_denied")
        self.ensure_actionable(now=now)
        self.ensure_recipient_matches(actor_email=actor_email)
        cleaned_user = (actor_user_id or "").strip()
        if not cleaned_user:
            raise ValidationError("actor_user_id is required to accept an invitation")
        ts = _utc(now)
        return replace(
            self,
            status=InvitationStatus.ACCEPTED,
            accepted_at=ts,
            accepted_by_user_id=cleaned_user,
            updated_at=ts,
            version=self.version + 1,
        )

    def reject(self, *, actor_email: str, now: datetime) -> OrganizationInviteEntity:
        self.ensure_actionable(now=now)
        self.ensure_recipient_matches(actor_email=actor_email)
        ts = _utc(now)
        return replace(
            self,
            status=InvitationStatus.REJECTED,
            rejected_at=ts,
            updated_at=ts,
            version=self.version + 1,
        )

    def revoke(self, *, actor_user_id: str, now: datetime, organization: OrganizationEntity) -> OrganizationInviteEntity:
        if organization.organization_id != self.organization_id:
            raise AuthorizationError("Invitation revocation cannot cross tenant boundaries", code="cross_tenant_denied")
        if self.status != InvitationStatus.PENDING:
            raise InvalidStateTransitionError(
                f"Only pending invitations can be revoked (current state: '{self.status.value}')",
                code="invalid_invite_transition",
            )
        cleaned_actor = (actor_user_id or "").strip()
        if not cleaned_actor:
            raise ValidationError("actor_user_id is required to revoke an invitation")
        ts = _utc(now)
        return replace(
            self,
            status=InvitationStatus.REVOKED,
            revoked_at=ts,
            revoked_by_user_id=cleaned_actor,
            updated_at=ts,
            version=self.version + 1,
        )


def ensure_no_duplicate_pending_invite(
    existing_invites: Sequence[OrganizationInviteEntity],
    *,
    organization_id: str,
    invited_email: str,
    now: datetime,
) -> None:
    """Prevent duplicate active pending invites for the same normalized email within one organization."""
    normalized_target = normalize_invite_email(invited_email)
    ts = _utc(now)
    for invite in existing_invites:
        if invite.organization_id != organization_id:
            continue
        if invite.invited_email != normalized_target:
            continue
        if invite.status == InvitationStatus.PENDING and not invite.is_expired_at(ts):
            raise DuplicateResourceError(
                "An active pending invitation already exists for this email in this organization",
                code="duplicate_pending_invite",
            )


class InviteDeliveryPort(Protocol):
    """Outbound port for dispatching organization invitation tokens without embedding SMTP/HTTP logic."""

    def send_organization_invite(
        self,
        *,
        invitation: OrganizationInviteEntity,
        organization_name: str,
        raw_token: str,
        invited_by_name: str,
    ) -> bool: ...
