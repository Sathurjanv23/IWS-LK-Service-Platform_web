"""Pure domain entities, identifiers, slug normalization, and lifecycle invariants for organizations."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum

from app.shared.errors import DomainRuleError, InvalidStateTransitionError, ValidationError

_SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")

RESERVED_ORG_SLUGS: frozenset[str] = frozenset(
    {
        "admin",
        "admins",
        "api",
        "auth",
        "billing",
        "docs",
        "health",
        "individual",
        "login",
        "logout",
        "me",
        "null",
        "org",
        "organization",
        "organizations",
        "orgs",
        "personal",
        "platform",
        "public",
        "register",
        "root",
        "settings",
        "static",
        "support",
        "system",
        "undefined",
        "uploads",
        "v1",
        "worker",
        "workers",
        "www",
    }
)


class OrganizationType(str, Enum):
    """Supported legal/operational organization categories."""

    ENTERPRISE = "enterprise"
    SMB = "smb"
    AGENCY = "agency"
    NONPROFIT = "nonprofit"
    COOPERATIVE = "cooperative"
    SOLE_PROPRIETORSHIP = "sole_proprietorship"


class OrganizationStatus(str, Enum):
    """Organization tenant lifecycle states."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"
    DELETION_PENDING = "deletion_pending"


_ALLOWED_STATUS_TRANSITIONS: dict[OrganizationStatus, frozenset[OrganizationStatus]] = {
    OrganizationStatus.ACTIVE: frozenset(
        {
            OrganizationStatus.SUSPENDED,
            OrganizationStatus.ARCHIVED,
            OrganizationStatus.DELETION_PENDING,
        }
    ),
    OrganizationStatus.SUSPENDED: frozenset(
        {
            OrganizationStatus.ACTIVE,
            OrganizationStatus.ARCHIVED,
            OrganizationStatus.DELETION_PENDING,
        }
    ),
    OrganizationStatus.DELETION_PENDING: frozenset(
        {
            OrganizationStatus.ACTIVE,
            OrganizationStatus.ARCHIVED,
        }
    ),
    OrganizationStatus.ARCHIVED: frozenset(),
}


def _strip_control_chars(value: str) -> str:
    return _CONTROL_CHARS_RE.sub(" ", value or "").strip()


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_org_slug(raw_slug: str) -> str:
    """Validate and normalize an explicit organization slug."""
    cleaned = _strip_control_chars(raw_slug).lower()
    if "--" in cleaned:
        raise ValidationError("Organization slug cannot contain consecutive hyphens")
    if not _SLUG_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            "Organization slug must be 3-63 characters of lowercase letters, digits, or single hyphens"
        )
    if cleaned in RESERVED_ORG_SLUGS:
        raise ValidationError(f"Organization slug '{cleaned}' is reserved")
    return cleaned


def derive_org_slug(display_name: str, explicit_slug: str | None = None) -> str:
    """Use an explicit slug when given or derive a deterministic slug from display_name."""
    if explicit_slug is not None and explicit_slug.strip():
        return normalize_org_slug(explicit_slug)
    raw = _strip_control_chars(display_name).lower()
    collapsed = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    collapsed = re.sub(r"-{2,}", "-", collapsed)
    if len(collapsed) < 3 or not _SLUG_PATTERN.fullmatch(collapsed):
        raise ValidationError("Unable to derive a valid 3-63 character slug from display name")
    if collapsed in RESERVED_ORG_SLUGS:
        raise ValidationError(f"Derived slug '{collapsed}' is reserved; specify an explicit slug")
    return collapsed


def normalize_display_name(value: str) -> str:
    """Validate and normalize a tenant display name."""
    cleaned = re.sub(r"\s+", " ", _strip_control_chars(value)).strip()
    if len(cleaned) < 2 or len(cleaned) > 120:
        raise ValidationError("Display name must be between 2 and 120 characters")
    return cleaned


def normalize_legal_name(value: str | None, fallback_display_name: str | None = None) -> str:
    """Validate legal name independently of display name, using display fallback only when omitted."""
    candidate = value if value is not None and value.strip() else (fallback_display_name or "")
    cleaned = re.sub(r"\s+", " ", _strip_control_chars(candidate)).strip()
    if len(cleaned) < 2 or len(cleaned) > 180:
        raise ValidationError("Legal name must be between 2 and 180 characters")
    return cleaned


def parse_organization_type(raw_type: OrganizationType | str) -> OrganizationType:
    """Parse and validate OrganizationType case-insensitively."""
    if isinstance(raw_type, OrganizationType):
        return raw_type
    normalized = _strip_control_chars(str(raw_type)).lower()
    try:
        return OrganizationType(normalized)
    except ValueError as exc:
        raise ValidationError(f"Unsupported organization type '{raw_type}'") from exc


def parse_organization_status(raw_status: OrganizationStatus | str) -> OrganizationStatus:
    """Parse and validate OrganizationStatus case-insensitively."""
    if isinstance(raw_status, OrganizationStatus):
        return raw_status
    normalized = _strip_control_chars(str(raw_status)).lower()
    try:
        return OrganizationStatus(normalized)
    except ValueError as exc:
        raise ValidationError(f"Unsupported organization status '{raw_status}'") from exc


@dataclass(frozen=True)
class OrganizationEntity:
    """Immutable snapshot of a multi-tenant organization aggregate."""

    organization_id: str
    slug: str
    display_name: str
    legal_name: str
    org_type: OrganizationType
    status: OrganizationStatus
    owner_user_id: str
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime
    version: int = 1
    suspended_at: datetime | None = None
    suspension_reason: str | None = None
    archived_at: datetime | None = None
    deletion_requested_at: datetime | None = None
    retention_until: datetime | None = None
    contact_email: str | None = None
    country_code: str = "LK"

    def __post_init__(self) -> None:
        if not (self.organization_id or "").strip():
            raise ValidationError("organization_id is required")
        if not (self.owner_user_id or "").strip():
            raise ValidationError("owner_user_id is required")
        if not (self.created_by_user_id or "").strip():
            raise ValidationError("created_by_user_id is required")
        object.__setattr__(self, "organization_id", self.organization_id.strip())
        object.__setattr__(self, "owner_user_id", self.owner_user_id.strip())
        object.__setattr__(self, "created_by_user_id", self.created_by_user_id.strip())
        object.__setattr__(self, "slug", normalize_org_slug(self.slug))
        normalized_display = normalize_display_name(self.display_name)
        object.__setattr__(self, "display_name", normalized_display)
        object.__setattr__(self, "legal_name", normalize_legal_name(self.legal_name, normalized_display))
        object.__setattr__(self, "org_type", parse_organization_type(self.org_type))
        object.__setattr__(self, "status", parse_organization_status(self.status))
        object.__setattr__(self, "created_at", _ensure_utc(self.created_at))
        object.__setattr__(self, "updated_at", _ensure_utc(self.updated_at))
        country = _strip_control_chars(self.country_code).upper() or "LK"
        if len(country) != 2 or not country.isalpha():
            raise ValidationError("country_code must be a 2-letter ISO code")
        object.__setattr__(self, "country_code", country)
        if self.version < 1:
            raise ValidationError("version must be >= 1")

    @property
    def is_active(self) -> bool:
        return self.status == OrganizationStatus.ACTIVE

    @property
    def is_suspended(self) -> bool:
        return self.status == OrganizationStatus.SUSPENDED

    def ensure_active_for_mutation(self) -> None:
        """Fail closed whenever workspace mutations are attempted on non-active tenants."""
        if not self.is_active:
            raise DomainRuleError(
                f"Organization '{self.slug}' is '{self.status.value}' and does not allow workspace mutations",
                code="organization_not_active",
            )

    def can_transition_to(self, target: OrganizationStatus) -> bool:
        return target in _ALLOWED_STATUS_TRANSITIONS[self.status]

    def update_profile(
        self,
        *,
        display_name: str | None = None,
        legal_name: str | None = None,
        org_type: OrganizationType | str | None = None,
        contact_email: str | None = None,
        country_code: str | None = None,
        now: datetime,
    ) -> OrganizationEntity:
        self.ensure_active_for_mutation()
        next_display = normalize_display_name(display_name) if display_name is not None else self.display_name
        next_legal = normalize_legal_name(legal_name) if legal_name is not None else self.legal_name
        next_type = parse_organization_type(org_type) if org_type is not None else self.org_type
        next_email = self.contact_email
        if contact_email is not None:
            cleaned_email = _strip_control_chars(contact_email).lower()
            if cleaned_email and ("@" not in cleaned_email or " " in cleaned_email):
                raise ValidationError("Invalid organization contact_email")
            next_email = cleaned_email or None
        next_country = country_code if country_code is not None else self.country_code
        return replace(
            self,
            display_name=next_display,
            legal_name=next_legal,
            org_type=next_type,
            contact_email=next_email,
            country_code=next_country,
            updated_at=_ensure_utc(now),
            version=self.version + 1,
        )

    def suspend(self, *, reason: str, now: datetime) -> OrganizationEntity:
        if not self.can_transition_to(OrganizationStatus.SUSPENDED):
            raise InvalidStateTransitionError(
                f"Cannot suspend organization from '{self.status.value}'",
                code="invalid_org_transition",
            )
        cleaned_reason = _strip_control_chars(reason)
        if len(cleaned_reason) < 5:
            raise ValidationError("Suspension reason must be at least 5 characters")
        ts = _ensure_utc(now)
        return replace(
            self,
            status=OrganizationStatus.SUSPENDED,
            suspended_at=ts,
            suspension_reason=cleaned_reason[:280],
            updated_at=ts,
            version=self.version + 1,
        )

    def reactivate(self, *, now: datetime) -> OrganizationEntity:
        if not self.can_transition_to(OrganizationStatus.ACTIVE):
            raise InvalidStateTransitionError(
                f"Cannot reactivate organization from '{self.status.value}'",
                code="invalid_org_transition",
            )
        ts = _ensure_utc(now)
        return replace(
            self,
            status=OrganizationStatus.ACTIVE,
            suspended_at=None,
            suspension_reason=None,
            deletion_requested_at=None,
            retention_until=None,
            updated_at=ts,
            version=self.version + 1,
        )

    def archive(self, *, now: datetime, active_workflow_count: int = 0) -> OrganizationEntity:
        if active_workflow_count > 0:
            raise DomainRuleError(
                "Cannot archive organization while active tasks or pending assignments exist",
                code="active_org_workflows_present",
            )
        if not self.can_transition_to(OrganizationStatus.ARCHIVED):
            raise InvalidStateTransitionError(
                f"Cannot archive organization from '{self.status.value}'",
                code="invalid_org_transition",
            )
        ts = _ensure_utc(now)
        return replace(
            self,
            status=OrganizationStatus.ARCHIVED,
            archived_at=ts,
            updated_at=ts,
            version=self.version + 1,
        )

    def request_deletion(
        self,
        *,
        now: datetime,
        active_workflow_count: int = 0,
        retention_days: int = 30,
    ) -> OrganizationEntity:
        if active_workflow_count > 0:
            raise DomainRuleError(
                "Cannot request deletion while active tasks or open workflows remain",
                code="active_org_workflows_present",
            )
        if not self.can_transition_to(OrganizationStatus.DELETION_PENDING):
            raise InvalidStateTransitionError(
                f"Cannot request deletion from '{self.status.value}'",
                code="invalid_org_transition",
            )
        if retention_days < 7 or retention_days > 365:
            raise ValidationError("retention_days must be between 7 and 365")
        ts = _ensure_utc(now)
        return replace(
            self,
            status=OrganizationStatus.DELETION_PENDING,
            deletion_requested_at=ts,
            retention_until=ts + timedelta(days=retention_days),
            updated_at=ts,
            version=self.version + 1,
        )

    def transfer_owner(self, *, new_owner_user_id: str, now: datetime) -> OrganizationEntity:
        self.ensure_active_for_mutation()
        cleaned_new_owner = _strip_control_chars(new_owner_user_id)
        if not cleaned_new_owner:
            raise ValidationError("new_owner_user_id is required")
        if cleaned_new_owner == self.owner_user_id:
            raise DomainRuleError(
                "New owner must differ from current organization owner",
                code="same_org_owner",
            )
        return replace(
            self,
            owner_user_id=cleaned_new_owner,
            updated_at=_ensure_utc(now),
            version=self.version + 1,
        )
