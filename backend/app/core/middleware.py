import json
import re
import time
import uuid

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.exceptions import build_error_payload
from app.core.logging import get_logger, sanitize_log_payload

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_logger = get_logger("dsa_virtual_lab.http")

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cache-Control": "no-store",
}


def resolve_request_id(raw_value: str | None) -> str:
    """Return validated incoming X-Request-ID or generate a fresh UUID4 hex ID."""
    if raw_value and _REQUEST_ID_RE.match(raw_value):
        return raw_value
    return uuid.uuid4().hex


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, security headers, duration timing, and structured logs."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = resolve_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = request_id
        start = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content=build_error_payload(
                    code="INTERNAL_SERVER_ERROR",
                    message="Internal server error",
                    request_id=request_id,
                ),
            )

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        route = request.scope.get("route")
        route_template = getattr(route, "path", "<unmatched>")

        response.headers["X-Request-ID"] = request_id
        for header_name, header_val in SECURITY_HEADERS.items():
            response.headers.setdefault(header_name, header_val)

        log_entry = sanitize_log_payload(
            {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "route": route_template,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            }
        )
        _logger.info(json.dumps(log_entry))
        return response
