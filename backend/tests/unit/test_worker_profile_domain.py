"""Unit tests for pure worker profile domain entity, completeness, and anti-impersonation invariants."""

from __future__ import annotations

import pytest
from app.modules.workers.domain import (
    ContactVisibilityMode,
    ProfileLifecycleStatus,
    ServiceLocation,
    WorkerProfileEntity,
    normalize_languages,
    validate_anti_impersonation,
)
from app.shared.errors import (
    AuthorizationError,
    DomainRuleError,
    InvalidStateTransitionError,
    ValidationError,
)


def test_create_worker_profile_normalizes_fields_and_languages() -> None:
    profile = WorkerProfileEntity.create(
        worker_user_id="user_001",
        display_name="  Kamal   Perera  ",
        headline="Certified Electrician",
        bio="Licensed domestic and commercial electrician with 8 years of experience.",
        primary_category="Electrical",
        district="Colombo",
        town="Dehiwala",
        service_radius_km=30,
        remote_eligible=False,
        preferred_language="si",
        spoken_languages=["English", "Tamil"],
        hourly_rate_lkr=2500.0,
    )
    assert profile.profile_id.startswith("wp_")
    assert profile.display_name == "Kamal Perera"
    assert profile.preferred_language == "si"
    # Preferred language is always included first if omitted from spoken_languages
    assert profile.spoken_languages == ("si", "en", "ta")
    assert profile.lifecycle_status == ProfileLifecycleStatus.DRAFT
    assert profile.is_publicly_visible() is False


def test_anti_impersonation_rejects_reserved_official_terms() -> None:
    with pytest.raises(ValidationError, match="reserved or impersonation"):
        WorkerProfileEntity.create(
            worker_user_id="user_002",
            display_name="IWS.LK Admin Support",
        )
    with pytest.raises(ValidationError, match="reserved or impersonation"):
        validate_anti_impersonation("Official Support Officer", field_name="headline")


def test_service_location_validates_radius_bounds() -> None:
    loc = ServiceLocation(district="Kandy", town="Peradeniya", service_radius_km=15, remote_eligible=True)
    assert loc.district == "Kandy"
    assert loc.remote_eligible is True

    with pytest.raises(ValidationError, match="1 and 250"):
        ServiceLocation(district="Kandy", service_radius_km=0)
    with pytest.raises(ValidationError, match="1 and 250"):
        ServiceLocation(district="Kandy", service_radius_km=300)


def test_normalize_languages_rejects_unknown_codes() -> None:
    assert normalize_languages(["en", "TA", "Sinhala", "en"]) == ("en", "ta", "si")
    with pytest.raises(ValidationError, match="Unsupported language"):
        normalize_languages(["fr"])


def test_ownership_and_lifecycle_transitions_enforce_invariants() -> None:
    profile = WorkerProfileEntity.create(
        worker_user_id="worker_1",
        display_name="Nimal Silva",
        contact_visibility=ContactVisibilityMode.HIDDEN,
    )
    profile.assert_owner("worker_1")
    with pytest.raises(AuthorizationError):
        profile.assert_owner("worker_2")

    # Cannot jump directly from DRAFT to HIDDEN
    with pytest.raises(InvalidStateTransitionError):
        profile.transition_to(ProfileLifecycleStatus.HIDDEN)

    active = profile.transition_to(ProfileLifecycleStatus.ACTIVE)
    assert active.is_publicly_visible() is True
    assert active.version == 2

    # Suspension requires a meaningful reason
    with pytest.raises(ValidationError, match="at least 5 characters"):
        active.transition_to(ProfileLifecycleStatus.SUSPENDED, reason="bad")

    suspended = active.transition_to(ProfileLifecycleStatus.SUSPENDED, reason="Fake license reported")
    assert suspended.is_publicly_visible() is False
    assert suspended.suspended_reason == "Fake license reported"
    with pytest.raises(DomainRuleError, match="Suspended"):
        suspended.assert_editable()

    reinstated = suspended.transition_to(ProfileLifecycleStatus.ACTIVE)
    assert reinstated.suspended_reason is None
    assert reinstated.is_publicly_visible() is True


def test_completeness_calculation_and_verification_readiness() -> None:
    minimal = WorkerProfileEntity.create(
        worker_user_id="worker_3",
        display_name="Suresh Kumar",
    )
    snap_min = minimal.compute_completeness(skills_count=0, qualifications_count=0, portfolio_count=0)
    assert snap_min.score_percent == 15  # display_name (10) + spoken_languages (5)
    assert snap_min.ready_for_verification is False
    assert "skills" in snap_min.missing_fields

    complete = WorkerProfileEntity.create(
        worker_user_id="worker_3",
        display_name="Suresh Kumar",
        headline="Master Plumber & Pipefitter",
        bio="10 years fixing residential plumbing, water pumps, and solar heaters across Galle.",
        primary_category="Plumbing",
        district="Galle",
        hourly_rate_lkr=2000.0,
    )
    snap_full = complete.compute_completeness(skills_count=3, qualifications_count=1, portfolio_count=2)
    assert snap_full.score_percent == 100
    assert snap_full.missing_fields == ()
    assert snap_full.ready_for_verification is True

    suspended = complete.transition_to(ProfileLifecycleStatus.SUSPENDED, reason="Policy violation")
    assert suspended.compute_completeness(skills_count=3).ready_for_verification is False
