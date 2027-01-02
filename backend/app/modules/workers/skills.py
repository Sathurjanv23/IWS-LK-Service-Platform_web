"""Pure worker skill taxonomy (EN/TA/SI), proficiency, experience validation, and duplicate prevention."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum

from app.shared.errors import DomainRuleError, DuplicateResourceError, NotFoundError, ValidationError

MAX_WORKER_SKILLS = 25
MAX_SKILL_EXPERIENCE_YEARS = 50
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_WHITESPACE_RE = re.compile(r"\s+")


def _clean(value: str | None) -> str:
    if value is None:
        return ""
    return _WHITESPACE_RE.sub(" ", _CONTROL_CHARS_RE.sub(" ", value).strip())


class ProficiencyLevel(str, Enum):
    """Canonical proficiency levels for worker skills (Seed 011)."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"

    @classmethod
    def parse(cls, raw: str | None) -> ProficiencyLevel:
        cleaned = _clean(raw).lower()
        if not cleaned:
            return cls.INTERMEDIATE
        try:
            return cls(cleaned)
        except ValueError as exc:
            raise ValidationError(
                f"Invalid proficiency level '{raw}'. Must be one of: beginner, intermediate, advanced, expert."
            ) from exc


@dataclass(frozen=True)
class SkillTaxonomyEntry:
    """Canonical multilingual skill taxonomy record (Seeds 009, 013)."""

    skill_code: str
    category: str
    label_en: str
    label_ta: str
    label_si: str
    aliases: tuple[str, ...] = ()

    def label_for(self, language: str = "en") -> str:
        lang = _clean(language).lower()
        if lang == "ta":
            return self.label_ta
        if lang == "si":
            return self.label_si
        return self.label_en

    def to_dict(self) -> dict[str, object]:
        return {
            "skill_code": self.skill_code,
            "category": self.category,
            "labels": {
                "en": self.label_en,
                "ta": self.label_ta,
                "si": self.label_si,
            },
            "aliases": list(self.aliases),
        }


SKILL_TAXONOMY_CATALOG: tuple[SkillTaxonomyEntry, ...] = (
    SkillTaxonomyEntry(
        skill_code="elec_domestic_wiring",
        category="Electrical",
        label_en="Domestic Electrical Wiring",
        label_ta="வீட்டு மின்சார வயரிங்",
        label_si="ගෘහස්ථ විදුලි රැහැන් ඇදීම",
        aliases=("wiring", "house wiring", "electrician"),
    ),
    SkillTaxonomyEntry(
        skill_code="elec_three_phase",
        category="Electrical",
        label_en="Three-Phase Industrial Electrical",
        label_ta="மூன்று கட்ட தொழிற்சாலை மின்சாரம்",
        label_si="ත්‍රි-අදියර කාර්මික විදුලි වැඩ",
        aliases=("3-phase", "industrial electrician", "panel wiring"),
    ),
    SkillTaxonomyEntry(
        skill_code="elec_solar_pv",
        category="Electrical",
        label_en="Solar PV Installation & Maintenance",
        label_ta="சூரிய மின்சக்தி நிறுவல் & பராமரிப்பு",
        label_si="සූර්ය බලශක්ති පද්ධති සවිකිරීම",
        aliases=("solar", "solar panel", "inverter"),
    ),
    SkillTaxonomyEntry(
        skill_code="plumb_pipefitting",
        category="Plumbing",
        label_en="Residential Plumbing & Pipefitting",
        label_ta="வீட்டு குழாய் பழுதுபார்ப்பு",
        label_si="ගෘහස්ථ ජලනල සවිකිරීම",
        aliases=("plumber", "pipe leak", "bathroom fitting"),
    ),
    SkillTaxonomyEntry(
        skill_code="plumb_water_pumps",
        category="Plumbing",
        label_en="Water Pump & Pressure System Repair",
        label_ta="நீர் பம்ப் பழுதுபார்ப்பு",
        label_si="ජල පොම්ප අලුත්වැඩියාව",
        aliases=("water pump", "motor repair", "pressure pump"),
    ),
    SkillTaxonomyEntry(
        skill_code="hvac_ac_service",
        category="AC & Refrigeration",
        label_en="Air Conditioning Installation & Servicing",
        label_ta="குளிரூட்டி நிறுவல் & பராமரிப்பு",
        label_si="වායු සමීකරණ සවිකිරීම හා නඩත්තුව",
        aliases=("ac repair", "ac service", "hvac", "inverter ac"),
    ),
    SkillTaxonomyEntry(
        skill_code="hvac_refrigeration",
        category="AC & Refrigeration",
        label_en="Refrigerator & Freezer Repair",
        label_ta="குளிர்சாதன பெட்டி பழுதுபார்ப்பு",
        label_si="ශීතකරණ අලුත්වැඩියාව",
        aliases=("fridge repair", "cooling", "deep freezer"),
    ),
    SkillTaxonomyEntry(
        skill_code="carp_furniture",
        category="Carpentry",
        label_en="Custom Carpentry & Furniture Repair",
        label_ta="மரவேலை & தளபாடங்கள் பழுதுபார்ப்பு",
        label_si="වඩු වැඩ හා ගෘහභාණ්ඩ අලුත්වැඩියාව",
        aliases=("carpenter", "woodwork", "door repair"),
    ),
    SkillTaxonomyEntry(
        skill_code="masonry_tiling",
        category="Masonry",
        label_en="Masonry, Plastering & Floor Tiling",
        label_ta="கொத்தனார் & டைல்ஸ் பதித்தல்",
        label_si="පෙදරේරු හා ටයිල් ඇල්ලීම",
        aliases=("mason", "tile laying", "brickwork", "concrete"),
    ),
    SkillTaxonomyEntry(
        skill_code="paint_interior_exterior",
        category="Painting",
        label_en="Interior & Exterior Painting",
        label_ta="உள் & வெளிப்புற வர்ணப்பூச்சு",
        label_si="අභ්‍යන්තර හා බාහිර තීන්ත ආලේප කිරීම",
        aliases=("painter", "wall painting", "waterproofing"),
    ),
    SkillTaxonomyEntry(
        skill_code="weld_metal_fab",
        category="Welding",
        label_en="Welding & Steel Gate Fabrication",
        label_ta="வெல்டிங் & இரும்பு கேட் தயாரிப்பு",
        label_si="වෙල්ඩින් හා යකඩ ගේට්ටු සෑදීම",
        aliases=("welder", "iron works", "grill fabrication"),
    ),
    SkillTaxonomyEntry(
        skill_code="roof_repair",
        category="Roofing",
        label_en="Roofing, Gutter & Leak Repair",
        label_ta="கூரை & வடிகால் பழுதுபார்ப்பு",
        label_si="වහල හා වැහි පීලි අලුත්වැඩියාව",
        aliases=("roof leak", "gutter", "ceiling"),
    ),
    SkillTaxonomyEntry(
        skill_code="clean_deep_home",
        category="Cleaning",
        label_en="Deep Home & Office Cleaning",
        label_ta="ஆழமான வீடு & அலுவலக சுத்தம்",
        label_si="ගැඹුරු නිවාස හා කාර්යාල පිරිසිදු කිරීම",
        aliases=("cleaning", "housekeeping", "sanitization"),
    ),
    SkillTaxonomyEntry(
        skill_code="garden_landscaping",
        category="Landscaping",
        label_en="Garden Maintenance & Tree Trimming",
        label_ta="தோட்ட பராமரிப்பு & மரம் வெட்டுதல்",
        label_si="ගෙවතු නඩත්තුව හා ගස් කැපීම",
        aliases=("gardening", "lawn", "landscaper"),
    ),
    SkillTaxonomyEntry(
        skill_code="tech_cctv_network",
        category="IT & Security",
        label_en="CCTV & Home Network Installation",
        label_ta="சிசிடிவி & இணைய நெட்வொர்க் நிறுவல்",
        label_si="CCTV හා ජාල පද්ධති සවිකිරීම",
        aliases=("cctv", "wifi", "router", "security camera"),
    ),
    SkillTaxonomyEntry(
        skill_code="appliance_washing_machine",
        category="Appliance Repair",
        label_en="Washing Machine & Home Appliance Repair",
        label_ta="சலவை இயந்திரம் & வீட்டு உபகரண பழுதுபார்ப்பு",
        label_si="රෙදි සෝදන යන්ත්‍ර හා ගෘහ උපකරණ අලුත්වැඩියාව",
        aliases=("washing machine", "microwave", "appliance"),
    ),
)

_TAXONOMY_BY_CODE: dict[str, SkillTaxonomyEntry] = {
    entry.skill_code: entry for entry in SKILL_TAXONOMY_CATALOG
}


def get_taxonomy_entry(skill_code: str) -> SkillTaxonomyEntry | None:
    return _TAXONOMY_BY_CODE.get(_clean(skill_code).lower())


def resolve_taxonomy_by_name(skill_name: str) -> SkillTaxonomyEntry | None:
    needle = _clean(skill_name).lower()
    if not needle:
        return None
    for entry in SKILL_TAXONOMY_CATALOG:
        if needle in (
            entry.skill_code.lower(),
            entry.label_en.lower(),
            entry.label_ta.lower(),
            entry.label_si.lower(),
        ) or any(needle == alias.lower() for alias in entry.aliases):
            return entry
    return None


def search_skill_taxonomy(
    query: str = "",
    *,
    category: str | None = None,
    limit: int = 20,
) -> list[SkillTaxonomyEntry]:
    """Search canonical multilingual skill taxonomy by query and/or category (Seed 015)."""
    bounded_limit = max(1, min(int(limit), 50))
    needle = _clean(query).lower()
    cat_needle = _clean(category).lower() if category else ""

    matches: list[SkillTaxonomyEntry] = []
    for entry in SKILL_TAXONOMY_CATALOG:
        if cat_needle and entry.category.lower() != cat_needle:
            continue
        if needle:
            haystack = " ".join(
                (
                    entry.skill_code,
                    entry.category,
                    entry.label_en,
                    entry.label_ta,
                    entry.label_si,
                    *entry.aliases,
                )
            ).lower()
            if needle not in haystack:
                continue
        matches.append(entry)
        if len(matches) >= bounded_limit:
            break
    return matches


@dataclass(frozen=True)
class WorkerSkillEntry:
    """Validated skill association owned by a worker profile (Seeds 010–014)."""

    skill_name: str
    category: str = "General"
    proficiency_level: ProficiencyLevel = ProficiencyLevel.INTERMEDIATE
    years_experience: int = 0
    skill_code: str | None = None
    verified: bool = False
    added_at: datetime = datetime.now(timezone.utc)

    def __post_init__(self) -> None:
        name = _clean(self.skill_name)
        category = _clean(self.category) or "General"
        if len(name) < 2 or len(name) > 80:
            raise ValidationError("skill_name must be between 2 and 80 characters.")
        if len(category) > 60:
            raise ValidationError("category must not exceed 60 characters.")
        if not isinstance(self.years_experience, int) or not (
            0 <= self.years_experience <= MAX_SKILL_EXPERIENCE_YEARS
        ):
            raise ValidationError(
                f"years_experience must be an integer between 0 and {MAX_SKILL_EXPERIENCE_YEARS}."
            )
        level = (
            self.proficiency_level
            if isinstance(self.proficiency_level, ProficiencyLevel)
            else ProficiencyLevel.parse(str(self.proficiency_level))
        )

        resolved_code: str | None = None
        if self.skill_code:
            entry = get_taxonomy_entry(self.skill_code)
            if entry is None:
                raise ValidationError(f"Unknown taxonomy skill_code '{self.skill_code}'.")
            resolved_code = entry.skill_code
            if category == "General":
                category = entry.category
        else:
            matched = resolve_taxonomy_by_name(name)
            if matched is not None:
                resolved_code = matched.skill_code
                if category == "General":
                    category = matched.category

        object.__setattr__(self, "skill_name", name)
        object.__setattr__(self, "category", category)
        object.__setattr__(self, "proficiency_level", level)
        object.__setattr__(self, "skill_code", resolved_code)


def add_worker_skill(
    existing: tuple[WorkerSkillEntry, ...] | list[WorkerSkillEntry],
    new_skill: WorkerSkillEntry,
    *,
    max_skills: int = MAX_WORKER_SKILLS,
) -> tuple[WorkerSkillEntry, ...]:
    """Add a skill while enforcing max cap and case-insensitive duplicate prevention (Seed 014)."""
    if len(existing) >= max_skills:
        raise DomainRuleError(f"Maximum limit of {max_skills} skills reached.")

    new_name_lower = new_skill.skill_name.lower()
    for sk in existing:
        if sk.skill_name.lower() == new_name_lower:
            raise DuplicateResourceError(f"Skill '{new_skill.skill_name}' already exists in your profile.")
        if new_skill.skill_code and sk.skill_code and sk.skill_code == new_skill.skill_code:
            raise DuplicateResourceError(
                f"Taxonomy skill '{new_skill.skill_code}' is already associated with your profile."
            )

    # New worker-added skills are ALWAYS self-reported (verified=False)
    safe_entry = replace(new_skill, verified=False)
    return (*existing, safe_entry)


def update_worker_skill(
    existing: tuple[WorkerSkillEntry, ...] | list[WorkerSkillEntry],
    skill_name: str,
    *,
    category: str | None = None,
    proficiency_level: ProficiencyLevel | str | None = None,
    years_experience: int | None = None,
) -> tuple[WorkerSkillEntry, ...]:
    """Update proficiency, experience, or category of an existing skill without altering verified status."""
    needle = _clean(skill_name).lower()
    updated: list[WorkerSkillEntry] = []
    found = False
    for sk in existing:
        if sk.skill_name.lower() == needle:
            found = True
            next_level = (
                sk.proficiency_level
                if proficiency_level is None
                else (
                    proficiency_level
                    if isinstance(proficiency_level, ProficiencyLevel)
                    else ProficiencyLevel.parse(proficiency_level)
                )
            )
            updated.append(
                WorkerSkillEntry(
                    skill_name=sk.skill_name,
                    category=category if category is not None else sk.category,
                    proficiency_level=next_level,
                    years_experience=(
                        years_experience if years_experience is not None else sk.years_experience
                    ),
                    skill_code=sk.skill_code,
                    verified=sk.verified,
                    added_at=sk.added_at,
                )
            )
        else:
            updated.append(sk)
    if not found:
        raise NotFoundError(f"Skill '{skill_name}' not found in profile.")
    return tuple(updated)


def remove_worker_skill(
    existing: tuple[WorkerSkillEntry, ...] | list[WorkerSkillEntry],
    skill_name: str,
) -> tuple[WorkerSkillEntry, ...]:
    """Remove a skill by case-insensitive name."""
    needle = _clean(skill_name).lower()
    remaining = tuple(sk for sk in existing if sk.skill_name.lower() != needle)
    if len(remaining) == len(existing):
        raise NotFoundError(f"Skill '{skill_name}' not found in profile.")
    return remaining
