"""Global domain/application exception handlers with RFC-9457 problem details and zero leak of internals."""

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.shared.errors import AppError

logger = logging.getLogger(__name__)


def _trace_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", None) or str(uuid.uuid4())


def _problem_response(
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    trace_id: str,
    validation_errors: list | None = None,
) -> JSONResponse:
    body = {
        "type": f"https://iws.lk/errors/{code}",
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "trace_id": trace_id,
    }
    if validation_errors is not None:
        body["validation_errors"] = validation_errors
    return JSONResponse(status_code=status, content=body, media_type="application/problem+json")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        trace_id = _trace_id(request)
        return _problem_response(
            status=exc.http_status,
            code=exc.code,
            title=exc.code.replace("_", " ").title(),
            detail=exc.message,
            trace_id=trace_id,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        trace_id = _trace_id(request)
        if request.url.path.startswith("/api/v1/"):
            safe_errors = [
                {
                    "loc": [str(part) for part in err.get("loc", ())],
                    "msg": str(err.get("msg", "Invalid input")),
                    "type": str(err.get("type", "value_error")),
                }
                for err in exc.errors()
            ]
            return _problem_response(
                status=422,
                code="validation_error",
                title="Validation Error",
                detail="Request validation failed",
                trace_id=trace_id,
                validation_errors=safe_errors,
            )
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        trace_id = _trace_id(request)
        logger.exception("Unhandled error trace_id=%s path=%s", trace_id, request.url.path)
        return _problem_response(
            status=500,
            code="internal_server_error",
            title="Internal Server Error",
            detail="An unexpected internal error occurred.",
            trace_id=trace_id,
        )
