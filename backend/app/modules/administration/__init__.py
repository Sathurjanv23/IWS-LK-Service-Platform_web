"""Administration bounded context module (compatibility facade)."""

from app.routes.admin_routes import router as admin_router

__all__ = ["admin_router"]
