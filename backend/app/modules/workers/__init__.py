"""Workers bounded context module (compatibility facade)."""

from app.routes.worker_routes import router as worker_router

__all__ = ["worker_router"]
