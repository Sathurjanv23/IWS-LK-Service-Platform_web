"""Marketplace & Discovery bounded context module (compatibility facade)."""

from app.routes.recommendation_routes import router as recommendation_router

__all__ = ["recommendation_router"]
