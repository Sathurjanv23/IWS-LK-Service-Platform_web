"""Jobs & Applications bounded context module (compatibility facade)."""

from app.routes.application_routes import router as application_router
from app.routes.client_routes import router as client_router
from app.routes.task_routes import router as task_router

__all__ = ["task_router", "application_router", "client_router"]
