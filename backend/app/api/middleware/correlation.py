"""Request correlation ID and structured access logging middleware."""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.infrastructure.observability.logging import (
    reset_correlation_id,
    sanitize_correlation_id,
    set_correlation_id,
)

logger = logging.getLogger("iws.http")


class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get("X-Correlation-ID")
        cid = sanitize_correlation_id(incoming) or str(uuid.uuid4())
        request.state.correlation_id = cid
        token = set_correlation_id(cid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            route = getattr(request.scope.get("route"), "path", request.url.path)
            logger.info(
                "method=%s route=%s status=%s duration_ms=%s",
                request.method,
                route,
                response.status_code,
                duration_ms,
            )
            response.headers["X-Correlation-ID"] = cid
            return response
        finally:
            reset_correlation_id(token)
