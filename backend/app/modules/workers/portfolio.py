"""Pure worker portfolio domain entities, media-link validation, visibility, and reorder invariants."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from enum import Enum

from app.shared.errors import AuthorizationError, DomainRuleError, NotFoundError, ValidationError

MAX_PORTFOLIO_ITEMS = 20
MAX_MEDIA_PER_ITEM = 6
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_WHITESPACE_RE = re.compile(r"\s+")
_SAFE_FILE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")
_SAFE_URL_PREFIXES = ("https://", "http://127.0.0.1:", "http://localhost:", "/uploads/portfolio/")


def _clean(value: str | None) -> str:
    if value is None:
        return ""
    return _WHITESPACE_RE.sub(" ", _CONTROL_CHARS_RE.sub(" ", value).strip())


def _clean_multiline(value: str | None) -> str:
    if value is None:
        return ""
    return re.sub(r"[\x00-\x09\x0b-\x1f\x7f]+", " ", value).strip()


class PortfolioVisibility(str, Enum):
    """Visibility control for portfolio showcase items (Seed 025)."""

    PUBLIC = "public"
    PRIVATE = "private"

    @classmethod
    def parse(cls, raw: str | None) -> PortfolioVisibility:
        cleaned = _clean(raw).lower()
        if not cleaned:
            return cls.PUBLIC
        try:
            return cls(cleaned)
        except ValueError as exc:
            raise ValidationError(
                f"Invalid portfolio visibility '{raw}'. Must be 'public' or 'private'."
            ) from exc


def validate_safe_media_url(url: str) -> str:
    """Reject javascript:, data:, traversal sequences, and untrusted schemes (Seed 021, 022)."""
    cleaned = _clean(url)
    if not cleaned or len(cleaned) > 500:
        raise ValidationError("Media URL must be between 1 and 500 characters.")
    if ".." in cleaned or "\\" in cleaned:
        raise ValidationError("Media URL contains forbidden path traversal characters.")
    lower = cleaned.lower()
    if lower.startswith(("javascript:", "data:", "vbscript:", "file:")):
        raise ValidationError("Media URL scheme is not allowed.")
    if not any(lower.startswith(prefix) for prefix in _SAFE_URL_PREFIXES):
        raise ValidationError(
            "Media URL must use HTTPS or an authorized portfolio upload path."
        )
    return cleaned


@dataclass(frozen=True)
class PortfolioMediaLink:
    """Linked media asset attached to a portfolio project (Seed 022)."""

    file_id: str
    url: str
    caption: str = ""

    def __post_init__(self) -> None:
        fid = _clean(self.file_id)
        if not _SAFE_FILE_ID_RE.match(fid):
            raise ValidationError(
                "file_id must be 4-64 alphanumeric, underscore, or hyphen characters."
            )
        safe_url = validate_safe_media_url(self.url)
        caption = _clean(self.caption)
        if len(caption) > 160:
            raise ValidationError("Media caption must not exceed 160 characters.")
        object.__setattr__(self, "file_id", fid)
        object.__setattr__(self, "url", safe_url)
        object.__setattr__(self, "caption", caption)


@dataclass(frozen=True)
class PortfolioItemEntity:
    """Worker portfolio showcase project entity (Seeds 017–025)."""

    item_id: str
    worker_user_id: str
    title: str
    description: str = ""
    category: str = "General"
    completion_date: str | None = None
    media_links: tuple[PortfolioMediaLink, ...] = ()
    visibility: PortfolioVisibility = PortfolioVisibility.PUBLIC
    display_order: int = 0
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)

    def __post_init__(self) -> None:
        item_id = _clean(self.item_id)
        worker_user_id = _clean(self.worker_user_id)
        title = _clean(self.title)
        description = _clean_multiline(self.description)
        category = _clean(self.category) or "General"

        if not item_id:
            raise ValidationError("item_id is required.")
        if not worker_user_id:
            raise ValidationError("worker_user_id is required.")
        if len(title) < 3 or len(title) > 120:
            raise ValidationError("Portfolio title must be between 3 and 120 characters.")
        if len(description) > 1500:
            raise ValidationError("Portfolio description must not exceed 1500 characters.")
        if len(category) > 60:
            raise ValidationError("Portfolio category must not exceed 60 characters.")
        if len(self.media_links) > MAX_MEDIA_PER_ITEM:
            raise ValidationError(
                f"Portfolio item cannot exceed {MAX_MEDIA_PER_ITEM} media attachments."
            )
        if self.display_order < 0:
            raise ValidationError("display_order must be >= 0.")

        normalized_date: str | None = None
        if self.completion_date:
            raw_date = _clean(self.completion_date)
            try:
                parsed = date.fromisoformat(raw_date)
            except ValueError as exc:
                raise ValidationError(
                    "completion_date must be a valid ISO date (YYYY-MM-DD)."
                ) from exc
            normalized_date = parsed.isoformat()

        vis = (
            self.visibility
            if isinstance(self.visibility, PortfolioVisibility)
            else PortfolioVisibility.parse(str(self.visibility))
        )

        object.__setattr__(self, "item_id", item_id)
        object.__setattr__(self, "worker_user_id", worker_user_id)
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "description", description)
        object.__setattr__(self, "category", category)
        object.__setattr__(self, "completion_date", normalized_date)
        object.__setattr__(self, "visibility", vis)

    @classmethod
    def create(
        cls,
        *,
        worker_user_id: str,
        title: str,
        description: str = "",
        category: str = "General",
        completion_date: str | None = None,
        media_links: tuple[PortfolioMediaLink, ...] = (),
        visibility: PortfolioVisibility = PortfolioVisibility.PUBLIC,
        display_order: int = 0,
        now: datetime | None = None,
    ) -> PortfolioItemEntity:
        ts = now or datetime.now(timezone.utc)
        return cls(
            item_id=f"pf_{uuid.uuid4().hex[:12]}",
            worker_user_id=worker_user_id,
            title=title,
            description=description,
            category=category,
            completion_date=completion_date,
            media_links=media_links,
            visibility=visibility,
            display_order=display_order,
            created_at=ts,
            updated_at=ts,
        )

    def assert_owner(self, actor_user_id: str) -> None:
        if _clean(actor_user_id) != self.worker_user_id:
            raise AuthorizationError("Only the portfolio owner may modify this item.")

    def is_publicly_visible(self) -> bool:
        return self.visibility == PortfolioVisibility.PUBLIC


def add_portfolio_item(
    existing: tuple[PortfolioItemEntity, ...] | list[PortfolioItemEntity],
    new_item: PortfolioItemEntity,
    *,
    max_items: int = MAX_PORTFOLIO_ITEMS,
) -> tuple[PortfolioItemEntity, ...]:
    """Append a portfolio item with cap enforcement and sequential display_order."""
    if len(existing) >= max_items:
        raise DomainRuleError(f"Maximum limit of {max_items} portfolio items reached.")
    ordered = replace(new_item, display_order=len(existing))
    return (*existing, ordered)


def reorder_portfolio_items(
    existing: tuple[PortfolioItemEntity, ...] | list[PortfolioItemEntity],
    ordered_item_ids: list[str] | tuple[str, ...],
    *,
    now: datetime | None = None,
) -> tuple[PortfolioItemEntity, ...]:
    """Reorder portfolio items atomically, requiring the exact set of existing item IDs (Seed 023)."""
    by_id = {item.item_id: item for item in existing}
    if len(ordered_item_ids) != len(by_id) or set(ordered_item_ids) != set(by_id.keys()):
        raise ValidationError(
            "ordered_item_ids must contain every existing portfolio item ID exactly once."
        )
    ts = now or datetime.now(timezone.utc)
    return tuple(
        replace(by_id[item_id], display_order=idx, updated_at=ts)
        for idx, item_id in enumerate(ordered_item_ids)
    )


def delete_portfolio_item(
    existing: tuple[PortfolioItemEntity, ...] | list[PortfolioItemEntity],
    item_id: str,
    *,
    actor_user_id: str,
) -> tuple[PortfolioItemEntity, ...]:
    """Remove a portfolio item after verifying ownership and re-index display_order (Seed 024)."""
    target = next((item for item in existing if item.item_id == item_id), None)
    if target is None:
        raise NotFoundError(f"Portfolio item '{item_id}' not found.")
    target.assert_owner(actor_user_id)
    remaining = [item for item in existing if item.item_id != item_id]
    return tuple(
        replace(item, display_order=idx) for idx, item in enumerate(remaining)
    )


def filter_public_portfolio(
    items: tuple[PortfolioItemEntity, ...] | list[PortfolioItemEntity],
) -> tuple[PortfolioItemEntity, ...]:
    """Return only PUBLIC portfolio items ordered by display_order (Seed 025)."""
    public_items = [item for item in items if item.is_publicly_visible()]
    public_items.sort(key=lambda item: item.display_order)
    return tuple(public_items)
