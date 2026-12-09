"""HTTP security response headers middleware for API endpoints and interactive docs."""

from __future__ import annotations

import base64
import hashlib
import re

from fastapi.openapi.docs import get_swagger_ui_html
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_DOC_PATHS = ("/docs", "/docs/oauth2-redirect", "/redoc")
_API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


def _swagger_inline_script_hashes() -> str:
    """Compute CSP sha256 tokens for FastAPI's built-in Swagger UI inline bootstrap script."""
    html = bytes(get_swagger_ui_html(openapi_url="/openapi.json", title="Swagger UI").body).decode("utf-8")
    scripts = re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", html, flags=re.DOTALL)
    tokens: list[str] = []
    for body in scripts:
        stripped = body.strip()
        if not stripped:
            continue
        # Match browser CSP hash evaluation over exact inner script bytes.
        digest = hashlib.sha256(body.encode("utf-8")).digest()
        tokens.append(f"'sha256-{base64.b64encode(digest).decode('ascii')}'")
    return " ".join(tokens)


_DOCS_SCRIPT_HASHES = _swagger_inline_script_hashes()
_DOCS_CSP = (
    "default-src 'self'; "
    f"script-src 'self' https://cdn.jsdelivr.net {_DOCS_SCRIPT_HASHES}; "
    "style-src 'self' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline anti-clickjacking, MIME-sniffing, and CSP headers to HTTP responses."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")

        path = request.url.path
        csp = _DOCS_CSP if path in _DOC_PATHS or path.startswith(("/docs/", "/redoc/")) else _API_CSP
        response.headers.setdefault("Content-Security-Policy", csp)
        return response
