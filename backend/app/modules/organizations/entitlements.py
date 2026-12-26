"""Pure organization workspace settings, commercial entitlement contracts, seat rules, and read-only metering."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from app.shared.errors import DomainRuleError, ValidationError

_SUPPORTED_LOCALES: frozenset[str] = frozenset({"en", "ta", "si"})
_SUPPORTED_TASK_VISIBILITY: frozenset[str] = frozenset({"organization_only", "marketplace_public"})


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class WorkspacePlanTier(str, Enum):
    """Commercial readiness placeholder tiers (non-billing in FEAT-006)."""

    FREE_FOUNDATION = "free_foundation"
    GROWTH = "growth"
    ENTERPRISE = "enterprise"


@dataclass(frozen=True)
class TenantEntitlement:
    """Entitlement limits assigned to a tenant without triggering billing side-effects."""

    plan_tier: WorkspacePlanTier = WorkspacePlanTier.FREE_FOUNDATION
    max_seats: int = 10
    max_active_tasks: int = 100
    max_pending_invites: int = 25
    data_export_allowed: bool = True
    custom_rbac_allowed: bool = False
    billing_side_effects_enabled: Literal[False] = False

    def __post_init__(self) -> None:
        if isinstance(self.plan_tier, str) and not isinstance(self.plan_tier, WorkspacePlanTier):
            try:
                object.__setattr__(self, "plan_tier", WorkspacePlanTier(self.plan_tier.strip().lower()))
            except ValueError as exc:
                raise ValidationError(f"Unsupported plan_tier '{self.plan_tier}'") from exc
        if self.max_seats < 1 or self.max_seats > 10000:
            raise ValidationError("max_seats must be between 1 and 10000")
        if self.max_active_tasks < 1:
            raise ValidationError("max_active_tasks must be >= 1")
        if self.max_pending_invites < 1:
            raise ValidationError("max_pending_invites must be >= 1")
        if self.billing_side_effects_enabled is not False:
            raise DomainRuleError(
                "FEAT-006 forbids live billing side-effects on TenantEntitlement",
                code="billing_side_effects_disallowed",
            )


def default_entitlement_for_tier(tier: WorkspacePlanTier | str) -> TenantEntitlement:
    """Return read-only entitlement baseline for a tier without creating subscriptions or invoices."""
    resolved = tier if isinstance(tier, WorkspacePlanTier) else WorkspacePlanTier(str(tier).strip().lower())
    if resolved == WorkspacePlanTier.GROWTH:
        return TenantEntitlement(
            plan_tier=WorkspacePlanTier.GROWTH,
            max_seats=50,
            max_active_tasks=500,
            max_pending_invites=100,
            data_export_allowed=True,
            custom_rbac_allowed=False,
        )
    if resolved == WorkspacePlanTier.ENTERPRISE:
        return TenantEntitlement(
            plan_tier=WorkspacePlanTier.ENTERPRISE,
            max_seats=500,
            max_active_tasks=10000,
            max_pending_invites=500,
            data_export_allowed=True,
            custom_rbac_allowed=True,
        )
    return TenantEntitlement(plan_tier=WorkspacePlanTier.FREE_FOUNDATION)


@dataclass(frozen=True)
class SeatUsageSummary:
    """Occupied seat computation combining active members and pending invitations."""

    active_members: int
    pending_invites: int
    max_seats: int

    def __post_init__(self) -> None:
        if self.active_members < 0 or self.pending_invites < 0:
            raise ValidationError("Member and invite counts must be non-negative")
        if self.max_seats < 1:
            raise ValidationError("max_seats must be >= 1")

    @property
    def occupied_seats(self) -> int:
        return self.active_members + self.pending_invites

    @property
    def available_seats(self) -> int:
        return max(0, self.max_seats - self.occupied_seats)

    def ensure_seat_available(self, additional: int = 1) -> None:
        if additional < 1:
            raise ValidationError("additional seats requested must be >= 1")
        if self.occupied_seats + additional > self.max_seats:
            raise DomainRuleError(
                f"Organization seat capacity reached ({self.occupied_seats}/{self.max_seats})",
                code="seat_limit_reached",
            )


@dataclass(frozen=True)
class UsageMeterSnapshot:
    """Non-billing usage telemetry snapshot prepared for future commercial features."""

    organization_id: str
    captured_at: datetime
    active_seats: int
    pending_invites: int
    active_tasks_count: int
    storage_files_count: int
    billing_triggered: Literal[False] = False

    def __post_init__(self) -> None:
        if not (self.organization_id or "").strip():
            raise ValidationError("organization_id is required")
        object.__setattr__(self, "organization_id", self.organization_id.strip())
        object.__setattr__(self, "captured_at", _utc(self.captured_at))
        for field_name in ("active_seats", "pending_invites", "active_tasks_count", "storage_files_count"):
            if getattr(self, field_name) < 0:
                raise ValidationError(f"{field_name} must be >= 0")
        if self.billing_triggered is not False:
            raise DomainRuleError(
                "Usage metering snapshots must never trigger live billing charges in FEAT-006",
                code="billing_side_effects_disallowed",
            )


@dataclass(frozen=True)
class OrganizationSettings:
    """Tenant-level workspace policies and localization defaults."""

    organization_id: str
    updated_at: datetime
    default_task_visibility: str = "marketplace_public"
    allow_external_worker_applications: bool = True
    require_member_invite_approval: bool = True
    default_locale: str = "en"
    audit_retention_days: int = 90
    data_export_enabled: bool = True
    version: int = 1

    def __post_init__(self) -> None:
        if not (self.organization_id or "").strip():
            raise ValidationError("organization_id is required")
        object.__setattr__(self, "organization_id", self.organization_id.strip())
        object.__setattr__(self, "updated_at", _utc(self.updated_at))
        vis = (self.default_task_visibility or "").strip().lower()
        if vis not in _SUPPORTED_TASK_VISIBILITY:
            raise ValidationError(f"Unsupported default_task_visibility '{self.default_task_visibility}'")
        object.__setattr__(self, "default_task_visibility", vis)
        locale = (self.default_locale or "").strip().lower()
        if locale not in _SUPPORTED_LOCALES:
            raise ValidationError(f"Unsupported default_locale '{self.default_locale}'")
        object.__setattr__(self, "default_locale", locale)
        if self.audit_retention_days < 30 or self.audit_retention_days > 3650:
            raise ValidationError("audit_retention_days must be between 30 and 3650")
        if self.version < 1:
            raise ValidationError("version must be >= 1")

    def update(
        self,
        *,
        default_task_visibility: str | None = None,
        allow_external_worker_applications: bool | None = None,
        require_member_invite_approval: bool | None = None,
        default_locale: str | None = None,
        audit_retention_days: int | None = None,
        data_export_enabled: bool | None = None,
        now: datetime,
    ) -> OrganizationSettings:
        return replace(
            self,
            default_task_visibility=(
                default_task_visibility if default_task_visibility is not None else self.default_task_visibility
            ),
            allow_external_worker_applications=(
                allow_external_worker_applications
                if allow_external_worker_applications is not None
                else self.allow_external_worker_applications
            ),
            require_member_invite_approval=(
                require_member_invite_approval
                if require_member_invite_approval is not None
                else self.require_member_invite_approval
            ),
            default_locale=default_locale if default_locale is not None else self.default_locale,
            audit_retention_days=(
                audit_retention_days if audit_retention_days is not None else self.audit_retention_days
            ),
            data_export_enabled=(
                data_export_enabled if data_export_enabled is not None else self.data_export_enabled
            ),
            updated_at=_utc(now),
            version=self.version + 1,
        )


@dataclass(frozen=True)
class OrganizationExportSummary:
    """Tenant-scoped metadata export contract omitting credentials, tokens, and internal keys."""

    organization_id: str
    slug: str
    display_name: str
    legal_name: str
    status: str
    exported_at: datetime
    requested_by_user_id: str
    member_count: int
    pending_invite_count: int
    task_count: int
    file_count: int
    settings: OrganizationSettings
    usage_snapshot: UsageMeterSnapshot
    billing_side_effects: Literal[False] = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "exported_at", _utc(self.exported_at))
        if self.settings.organization_id != self.organization_id:
            raise DomainRuleError("Export settings must belong to the exported organization", code="tenant_mismatch")
        if self.usage_snapshot.organization_id != self.organization_id:
            raise DomainRuleError("Export usage snapshot must belong to the exported organization", code="tenant_mismatch")
        if self.billing_side_effects is not False:
            raise DomainRuleError("Export summary must never trigger billing side-effects")


def build_usage_meter_snapshot(
    *,
    organization_id: str,
    captured_at: datetime,
    active_seats: int,
    pending_invites: int,
    active_tasks_count: int,
    storage_files_count: int,
) -> UsageMeterSnapshot:
    """Construct a read-only UsageMeterSnapshot without any billing charge behavior."""
    return UsageMeterSnapshot(
        organization_id=organization_id,
        captured_at=captured_at,
        active_seats=active_seats,
        pending_invites=pending_invites,
        active_tasks_count=active_tasks_count,
        storage_files_count=storage_files_count,
        billing_triggered=False,
    )
