"""Trust & Reviews bounded context module (compatibility facade)."""

from app.routes.review_routes import router as review_router

__all__ = ["review_router"]
