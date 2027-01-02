"""Unit tests for worker portfolio domain entities, media validation, visibility, and reorder."""

from __future__ import annotations

import pytest
from app.modules.workers.portfolio import (
    PortfolioItemEntity,
    PortfolioMediaLink,
    PortfolioVisibility,
    add_portfolio_item,
    delete_portfolio_item,
    filter_public_portfolio,
    reorder_portfolio_items,
    validate_safe_media_url,
)
from app.shared.errors import AuthorizationError, DomainRuleError, NotFoundError, ValidationError


def test_portfolio_media_link_blocks_unsafe_schemes_and_traversal() -> None:
    link = PortfolioMediaLink(
        file_id="img_12345678",
        url="/uploads/portfolio/img_12345678.webp",
        caption="Completed distribution board",
    )
    assert link.file_id == "img_12345678"

    with pytest.raises(ValidationError, match="not allowed"):
        validate_safe_media_url("javascript:alert(1)")

    with pytest.raises(ValidationError, match="traversal"):
        validate_safe_media_url("/uploads/portfolio/../../.env")

    with pytest.raises(ValidationError, match="HTTPS"):
        validate_safe_media_url("http://untrusted.example.com/pic.png")


def test_portfolio_item_create_validates_dates_and_ownership() -> None:
    item = PortfolioItemEntity.create(
        worker_user_id="worker_1",
        title="Full House Rewiring in Maharagama",
        description="Replaced legacy fuse box with RCCB/MCB distribution panel.",
        category="Electrical",
        completion_date="2026-11-15",
        visibility=PortfolioVisibility.PUBLIC,
    )
    assert item.item_id.startswith("pf_")
    assert item.completion_date == "2026-11-15"
    item.assert_owner("worker_1")
    with pytest.raises(AuthorizationError):
        item.assert_owner("worker_2")

    with pytest.raises(ValidationError, match="YYYY-MM-DD"):
        PortfolioItemEntity.create(
            worker_user_id="worker_1",
            title="Bad Date Project",
            completion_date="15/11/2026",
        )


def test_portfolio_add_reorder_delete_and_public_visibility_filter() -> None:
    p1 = PortfolioItemEntity.create(
        worker_user_id="worker_1",
        title="Solar Inverter Setup",
        visibility=PortfolioVisibility.PUBLIC,
    )
    p2 = PortfolioItemEntity.create(
        worker_user_id="worker_1",
        title="Private Client Blueprint",
        visibility=PortfolioVisibility.PRIVATE,
    )
    p3 = PortfolioItemEntity.create(
        worker_user_id="worker_1",
        title="Commercial Pipe Upgrade",
        visibility=PortfolioVisibility.PUBLIC,
    )

    items = add_portfolio_item((), p1)
    items = add_portfolio_item(items, p2)
    items = add_portfolio_item(items, p3)
    assert [i.display_order for i in items] == [0, 1, 2]

    # Reorder must supply exact ID set
    with pytest.raises(ValidationError, match="exactly once"):
        reorder_portfolio_items(items, [p1.item_id, p2.item_id])

    reordered = reorder_portfolio_items(items, [p3.item_id, p1.item_id, p2.item_id])
    assert [i.item_id for i in reordered] == [p3.item_id, p1.item_id, p2.item_id]
    assert [i.display_order for i in reordered] == [0, 1, 2]

    # Public projection excludes PRIVATE items and preserves display_order
    public_only = filter_public_portfolio(reordered)
    assert [i.item_id for i in public_only] == [p3.item_id, p1.item_id]

    # Delete enforces ownership and re-indexes remaining items
    with pytest.raises(AuthorizationError):
        delete_portfolio_item(reordered, p1.item_id, actor_user_id="intruder")

    after_delete = delete_portfolio_item(reordered, p3.item_id, actor_user_id="worker_1")
    assert [i.item_id for i in after_delete] == [p1.item_id, p2.item_id]
    assert [i.display_order for i in after_delete] == [0, 1]

    with pytest.raises(NotFoundError):
        delete_portfolio_item(after_delete, "pf_missing", actor_user_id="worker_1")


def test_portfolio_max_items_cap() -> None:
    items = tuple(
        PortfolioItemEntity.create(worker_user_id="worker_1", title=f"Project Item {idx}")
        for idx in range(20)
    )
    with pytest.raises(DomainRuleError, match="Maximum limit of 20"):
        add_portfolio_item(
            items,
            PortfolioItemEntity.create(worker_user_id="worker_1", title="Overflow Project"),
        )
