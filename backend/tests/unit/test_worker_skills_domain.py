"""Unit tests for worker skills taxonomy (EN/TA/SI), proficiency, experience, and duplicate prevention."""

from __future__ import annotations

import pytest
from app.modules.workers.skills import (
    SKILL_TAXONOMY_CATALOG,
    ProficiencyLevel,
    WorkerSkillEntry,
    add_worker_skill,
    remove_worker_skill,
    search_skill_taxonomy,
    update_worker_skill,
)
from app.shared.errors import (
    DomainRuleError,
    DuplicateResourceError,
    NotFoundError,
    ValidationError,
)


def test_taxonomy_catalog_provides_trilingual_labels_and_search() -> None:
    assert len(SKILL_TAXONOMY_CATALOG) >= 15
    for entry in SKILL_TAXONOMY_CATALOG:
        assert entry.label_for("en") == entry.label_en
        assert entry.label_for("ta") == entry.label_ta
        assert entry.label_for("si") == entry.label_si

    # Search by English alias
    solar_hits = search_skill_taxonomy("inverter")
    assert any(e.skill_code == "elec_solar_pv" for e in solar_hits)

    # Search by Tamil label substring
    tamil_hits = search_skill_taxonomy("மின்சார")
    assert len(tamil_hits) >= 1

    # Search by Sinhala label substring
    sinhala_hits = search_skill_taxonomy("ජලනල")
    assert any(e.skill_code == "plumb_pipefitting" for e in sinhala_hits)

    # Category filter
    plumb_only = search_skill_taxonomy("", category="Plumbing")
    assert len(plumb_only) >= 2
    assert all(e.category == "Plumbing" for e in plumb_only)


def test_worker_skill_entry_validates_proficiency_experience_and_taxonomy_code() -> None:
    skill = WorkerSkillEntry(
        skill_name="Domestic Electrical Wiring",
        proficiency_level=ProficiencyLevel.parse("EXPERT"),
        years_experience=12,
    )
    assert skill.skill_code == "elec_domestic_wiring"
    assert skill.category == "Electrical"
    assert skill.proficiency_level == ProficiencyLevel.EXPERT

    with pytest.raises(ValidationError, match="Invalid proficiency level"):
        ProficiencyLevel.parse("master_guru")

    with pytest.raises(ValidationError, match="between 0 and 50"):
        WorkerSkillEntry(skill_name="Wiring", years_experience=55)

    with pytest.raises(ValidationError, match="Unknown taxonomy skill_code"):
        WorkerSkillEntry(skill_name="Wiring", skill_code="does_not_exist")


def test_add_worker_skill_enforces_dedup_cap_and_strips_self_verified_flag() -> None:
    sk1 = WorkerSkillEntry(skill_name="Domestic Electrical Wiring", years_experience=5, verified=True)
    skills = add_worker_skill((), sk1)
    # Worker cannot self-assert verified=True
    assert skills[0].verified is False

    # Case-insensitive name duplicate rejected
    with pytest.raises(DuplicateResourceError):
        add_worker_skill(skills, WorkerSkillEntry(skill_name="domestic electrical wiring"))

    # Duplicate by taxonomy skill_code rejected even with different display name
    with pytest.raises(DuplicateResourceError):
        add_worker_skill(
            skills,
            WorkerSkillEntry(skill_name="House Wiring Pro", skill_code="elec_domestic_wiring"),
        )

    # Max cap enforced
    capped = tuple(WorkerSkillEntry(skill_name=f"Custom Skill {i}") for i in range(25))
    with pytest.raises(DomainRuleError, match="Maximum limit of 25"):
        add_worker_skill(capped, WorkerSkillEntry(skill_name="Custom Skill 26"))


def test_update_and_remove_worker_skill() -> None:
    skills = (
        WorkerSkillEntry(
            skill_name="Roofing, Gutter & Leak Repair",
            category="Roofing",
            proficiency_level=ProficiencyLevel.INTERMEDIATE,
            years_experience=3,
            verified=True,
        ),
    )
    updated = update_worker_skill(
        skills,
        "roofing, gutter & leak repair",
        proficiency_level="advanced",
        years_experience=6,
    )
    assert updated[0].proficiency_level == ProficiencyLevel.ADVANCED
    assert updated[0].years_experience == 6
    # Preserves server-owned verified flag on legitimate update
    assert updated[0].verified is True

    after_remove = remove_worker_skill(updated, "ROOFING, GUTTER & LEAK REPAIR")
    assert after_remove == ()

    with pytest.raises(NotFoundError):
        remove_worker_skill(after_remove, "Missing Skill")
