"""Pure worker profile domain entity, contact visibility, completeness, and anti-impersonation invariants."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum

from app.shared.errors import (
    AuthorizationError,
    DomainRuleError,
    InvalidStateTransitionError,
    ValidationError,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_WHITESPACE_RE = re.compile(r"\s+")

SUPPORTED_LANGUAGES: frozenset[str] = frozenset({"en", "ta", "si"})

# Terms disallowed in display_name / headline to prevent platform or government impersonation (Seed 074)
IMPERSONATION_RESERVED_PHRASES: tuple[str, ...] = (
    "iws official",
    "iws.lk official",
    "iws admin",
    "iws.lk admin",
    "iws staff",
    "iws support",
    "iws moderator",
    "verification admin",
    "super admin",
    "platform administrator",
    "official support",
    "government official",
    "sri lanka police",
)


class ProfileLifecycleStatus(str, Enum):
    """Lifecycle states of a worker profile."""

    DRAFT = "draft"
    ACTIVE = "active"
    HIDDEN = "hidden"
    SUSPENDED = "suspended"


class ContactVisibilityMode(str, Enum):
    """Controls how worker contact information is exposed on public projections."""

    HIDDEN = "hidden"
    VERIFIED_CLIENTS_ONLY = "verified_clients_only"
    PUBLIC = "public"


_ALLOWED_LIFECYCLE_TRANSITIONS: dict[ProfileLifecycleStatus, frozenset[ProfileLifecycleStatus]] = {
    ProfileLifecycleStatus.DRAFT: frozenset(
        {
            ProfileLifecycleStatus.ACTIVE,
            ProfileLifecycleStatus.SUSPENDED,
        }
    ),
    ProfileLifecycleStatus.ACTIVE: frozenset(
        {
            ProfileLifecycleStatus.HIDDEN,
            ProfileLifecycleStatus.SUSPENDED,
        }
    ),
    ProfileLifecycleStatus.HIDDEN: frozenset(
        {
            ProfileLifecycleStatus.ACTIVE,
            ProfileLifecycleStatus.SUSPENDED,
        }
    ),
    ProfileLifecycleStatus.SUSPENDED: frozenset(
        {
            ProfileLifecycleStatus.ACTIVE,
            ProfileLifecycleStatus.HIDDEN,
        }
    ),
}


def _clean_text(value: str | None) -> str:
    if value is None:
        return ""
    stripped = _CONTROL_CHARS_RE.sub(" ", value).strip()
    return _WHITESPACE_RE.sub(" ", stripped)


def _clean_multiline(value: str | None) -> str:
    if value is None:
        return ""
    # Preserve newlines while stripping other control characters
    cleaned = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]+", " ", value).strip()
    return cleaned


def validate_anti_impersonation(text: str, *, field_name: str) -> None:
    """Reject official platform or authority impersonation claims in public identity fields."""
    normalized = _clean_text(text).lower()
    for phrase in IMPERSONATION_RESERVED_PHRASES:
        if phrase in normalized:
            raise ValidationError(
                f"{field_name} cannot contain reserved or impersonation term '{phrase}'."
            )


def normalize_languages(languages: tuple[str, ...] | list[str] | None) -> tuple[str, ...]:
    """Normalize and deduplicate language codes against supported EN/TA/SI set."""
    if not languages:
        return ("en",)
    result: list[str] = []
    seen: set[str] = set()
    for raw in languages:
        code = _clean_text(str(raw)).lower()
        # Accept friendly legacy names as well
        alias_map = {
            "english": "en",
            "tamil": "ta",
            "sinhala": "si",
        }
        code = alias_map.get(code, code)
        if code not in SUPPORTED_LANGUAGES:
            raise ValidationError(
                f"Unsupported language '{raw}'. Supported languages: en, ta, si."
            )
        if code not in seen:
            seen.add(code)
            result.append(code)
    return tuple(result)


@dataclass(frozen=True)
class ServiceLocation:
    """Worker service location and coverage metadata (Seed 007)."""

    district: str
    town: str = ""
    address: str = ""
    service_radius_km: int = 25
    remote_eligible: bool = False

    def __post_init__(self) -> None:
        district = _clean_text(self.district)
        town = _clean_text(self.town)
        address = _clean_text(self.address)
        if len(district) > 80:
            raise ValidationError("District must not exceed 80 characters.")
        if len(town) > 80:
            raise ValidationError("Town must not exceed 80 characters.")
        if len(address) > 250:
            raise ValidationError("Address must not exceed 250 characters.")
        if not isinstance(self.service_radius_km, int) or not (1 <= self.service_radius_km <= 250):
            raise ValidationError("Service radius must be an integer between 1 and 250 km.")
        object.__setattr__(self, "district", district)
        object.__setattr__(self, "town", town)
        object.__setattr__(self, "address", address)


@dataclass(frozen=True)
class ProfileCompletenessSnapshot:
    """Deterministic profile completeness score and missing checklist items."""

    score_percent: int
    completed_fields: tuple[str, ...]
    missing_fields: tuple[str, ...]
    ready_for_verification: bool


@dataclass(frozen=True)
class WorkerProfileEntity:
    """Aggregate root for a worker's professional profile (Seeds 001–008, 073, 074)."""

    profile_id: str
    worker_user_id: str
    display_name: str
    headline: str = ""
    bio: str = ""
    primary_category: str = ""
    experience_years: int = 0
    hourly_rate_lkr: float = 0.0
    min_service_charge_lkr: float = 0.0
    contact_visibility: ContactVisibilityMode = ContactVisibilityMode.VERIFIED_CLIENTS_ONLY
    phone: str = ""
    preferred_language: str = "en"
    spoken_languages: tuple[str, ...] = ("en",)
    service_location: ServiceLocation = ServiceLocation(district="")
    avatar_url: str | None = None
    lifecycle_status: ProfileLifecycleStatus = ProfileLifecycleStatus.DRAFT
    suspended_reason: str | None = None
    version: int = 1
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)

    def __post_init__(self) -> None:
        profile_id = _clean_text(self.profile_id)
        worker_user_id = _clean_text(self.worker_user_id)
        display_name = _clean_text(self.display_name)
        headline = _clean_text(self.headline)
        bio = _clean_multiline(self.bio)
        primary_category = _clean_text(self.primary_category)
        phone = _clean_text(self.phone)

        if not profile_id:
            raise ValidationError("profile_id is required.")
        if not worker_user_id:
            raise ValidationError("worker_user_id is required.")
        if len(display_name) < 2 or len(display_name) > 100:
            raise ValidationError("display_name must be between 2 and 100 characters.")
        if len(headline) > 140:
            raise ValidationError("headline must not exceed 140 characters.")
        if len(bio) > 2000:
            raise ValidationError("bio must not exceed 2000 characters.")
        if len(primary_category) > 80:
            raise ValidationError("primary_category must not exceed 80 characters.")
        if len(phone) > 30:
            raise ValidationError("phone must not exceed 30 characters.")
        if self.experience_years < 0 or self.experience_years > 60:
            raise ValidationError("experience_years must be between 0 and 60.")
        if self.hourly_rate_lkr < 0 or self.hourly_rate_lkr > 1_000_000:
            raise ValidationError("hourly_rate_lkr must be between 0 and 1,000,000.")
        if self.min_service_charge_lkr < 0 or self.min_service_charge_lkr > 1_000_000:
            raise ValidationError("min_service_charge_lkr must be between 0 and 1,000,000.")
        if self.version < 1:
            raise ValidationError("version must be >= 1.")

        validate_anti_impersonation(display_name, field_name="display_name")
        if headline:
            validate_anti_impersonation(headline, field_name="headline")

        preferred = _clean_text(self.preferred_language).lower() or "en"
        if preferred not in SUPPORTED_LANGUAGES:
            raise ValidationError("preferred_language must be one of: en, ta, si.")

        normalized_langs = normalize_languages(self.spoken_languages)
        if preferred not in normalized_langs:
            normalized_langs = (preferred, *normalized_langs)

        object.__setattr__(self, "profile_id", profile_id)
        object.__setattr__(self, "worker_user_id", worker_user_id)
        object.__setattr__(self, "display_name", display_name)
        object.__setattr__(self, "headline", headline)
        object.__setattr__(self, "bio", bio)
        object.__setattr__(self, "primary_category", primary_category)
        object.__setattr__(self, "phone", phone)
        object.__setattr__(self, "preferred_language", preferred)
        object.__setattr__(self, "spoken_languages", normalized_langs)

    @classmethod
    def create(
        cls,
        *,
        worker_user_id: str,
        display_name: str,
        headline: str = "",
        bio: str = "",
        primary_category: str = "",
        district: str = "",
        town: str = "",
        address: str = "",
        service_radius_km: int = 25,
        remote_eligible: bool = False,
        phone: str = "",
        contact_visibility: ContactVisibilityMode = ContactVisibilityMode.VERIFIED_CLIENTS_ONLY,
        preferred_language: str = "en",
        spoken_languages: tuple[str, ...] | list[str] | None = None,
        experience_years: int = 0,
        hourly_rate_lkr: float = 0.0,
        min_service_charge_lkr: float = 0.0,
        avatar_url: str | None = None,
        now: datetime | None = None,
    ) -> WorkerProfileEntity:
        ts = now or datetime.now(timezone.utc)
        return cls(
            profile_id=f"wp_{uuid.uuid4().hex[:16]}",
            worker_user_id=worker_user_id,
            display_name=display_name,
            headline=headline,
            bio=bio,
            primary_category=primary_category,
            experience_years=experience_years,
            hourly_rate_lkr=hourly_rate_lkr,
            min_service_charge_lkr=min_service_charge_lkr,
            contact_visibility=contact_visibility,
            phone=phone,
            preferred_language=preferred_language,
            spoken_languages=normalize_languages(spoken_languages),
            service_location=ServiceLocation(
                district=district,
                town=town,
                address=address,
                service_radius_km=service_radius_km,
                remote_eligible=remote_eligible,
            ),
            avatar_url=avatar_url,
            lifecycle_status=ProfileLifecycleStatus.DRAFT,
            suspended_reason=None,
            version=1,
            created_at=ts,
            updated_at=ts,
        )

    def assert_owner(self, actor_user_id: str) -> None:
        if _clean_text(actor_user_id) != self.worker_user_id:
            raise AuthorizationError("Only the profile owner may modify this worker profile.")

    def assert_editable(self) -> None:
        if self.lifecycle_status == ProfileLifecycleStatus.SUSPENDED:
            raise DomainRuleError("Suspended worker profiles cannot be edited by the worker.")

    def is_publicly_visible(self) -> bool:
        return self.lifecycle_status == ProfileLifecycleStatus.ACTIVE

    def transition_to(
        self,
        new_status: ProfileLifecycleStatus,
        *,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> WorkerProfileEntity:
        if new_status == self.lifecycle_status:
            return self
        allowed = _ALLOWED_LIFECYCLE_TRANSITIONS.get(self.lifecycle_status, frozenset())
        if new_status not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition worker profile from '{self.lifecycle_status.value}' to '{new_status.value}'."
            )
        cleaned_reason = _clean_text(reason) if reason else None
        if new_status == ProfileLifecycleStatus.SUSPENDED and (not cleaned_reason or len(cleaned_reason) < 5):
            raise ValidationError("Suspending a worker profile requires a reason of at least 5 characters.")
        ts = now or datetime.now(timezone.utc)
        return replace(
            self,
            lifecycle_status=new_status,
            suspended_reason=cleaned_reason if new_status == ProfileLifecycleStatus.SUSPENDED else None,
            version=self.version + 1,
            updated_at=ts,
        )

    def compute_completeness(
        self,
        *,
        skills_count: int = 0,
        qualifications_count: int = 0,
        portfolio_count: int = 0,
    ) -> ProfileCompletenessSnapshot:
        """Compute deterministic completeness score and verification readiness (Seed 008)."""
        checks: list[tuple[str, bool, int]] = [
            ("display_name", len(self.display_name) >= 2, 10),
            ("headline", len(self.headline) >= 5, 10),
            ("bio", len(self.bio) >= 20, 15),
            ("primary_category", bool(self.primary_category), 10),
            ("service_district", bool(self.service_location.district), 10),
            ("spoken_languages", len(self.spoken_languages) >= 1, 5),
            ("pricing", self.hourly_rate_lkr > 0 or self.min_service_charge_lkr > 0, 10),
            ("skills", skills_count >= 1, 15),
            ("qualifications", qualifications_count >= 1, 10),
            ("portfolio", portfolio_count >= 1, 5),
        ]
        completed: list[str] = []
        missing: list[str] = []
        score = 0
        for name, passed, weight in checks:
            if passed:
                completed.append(name)
                score += weight
            else:
                missing.append(name)

        # Minimum baseline for submitting verification: display_name, bio, primary_category, service_district, >=1 skill
        required_for_verification = {
            "display_name",
            "bio",
            "primary_category",
            "service_district",
            "skills",
        }
        ready = required_for_verification.issubset(set(completed)) and (
            self.lifecycle_status != ProfileLifecycleStatus.SUSPENDED
        )
        return ProfileCompletenessSnapshot(
            score_percent=score,
            completed_fields=tuple(completed),
            missing_fields=tuple(missing),
            ready_for_verification=ready,
        )
