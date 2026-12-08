"""Notifications & Chat bounded context module (compatibility facade)."""

from app.routes.chat_routes import router as chat_router
from app.routes.notification_routes import router as notification_router

__all__ = ["notification_router", "chat_router"]
