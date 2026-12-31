from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError


class AppError(Exception):
    """Base domain/API error mapped to a structured JSON ErrorResponse."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "BAD_REQUEST",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, code="NOT_FOUND", status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict") -> None:
        super().__init__(message, code="CONFLICT", status_code=status.HTTP_409_CONFLICT)


class InvalidLifecycleError(AppError):
    def __init__(self, message: str = "Invalid lifecycle transition") -> None:
        super().__init__(
            message, code="INVALID_LIFECYCLE_TRANSITION", status_code=status.HTTP_400_BAD_REQUEST
        )


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            message, code="AUTHENTICATION_REQUIRED", status_code=status.HTTP_401_UNAUTHORIZED
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(message, code="ACCESS_DENIED", status_code=status.HTTP_403_FORBIDDEN)


def build_error_payload(
    *,
    code: str,
    message: str,
    request_id: str | None,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Construct the canonical ErrorResponse JSON dictionary."""
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": request_id,
    }
    if details is not None:
        error["details"] = details
    return {"error": error}


def _get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def register_exception_handlers(application: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""

    @application.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        headers: dict[str, str] | None = None
        retry_after = getattr(exc, "retry_after_seconds", None)
        if retry_after is not None:
            headers = {"Retry-After": str(retry_after)}
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=exc.code,
                message=exc.message,
                request_id=_get_request_id(request),
                details=exc.details,
            ),
            headers=headers,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_details = []
        for err in exc.errors():
            err_type = str(err.get("type", "value_error"))
            loc_parts = [str(part) for part in err.get("loc", ())]
            if err_type == "extra_forbidden" and loc_parts:
                loc_parts[-1] = "[unexpected_field]"
            msg = (
                "Invalid value"
                if err_type == "value_error"
                else str(err.get("msg", "Invalid value"))
            )
            sanitized_details.append(
                {
                    "loc": loc_parts,
                    "msg": msg,
                    "type": err_type,
                }
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=build_error_payload(
                code="VALIDATION_ERROR",
                message="Request validation failed",
                request_id=_get_request_id(request),
                details=sanitized_details,
            ),
        )

    @application.exception_handler(IntegrityError)
    async def handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
        if sqlstate == "23505":
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=build_error_payload(
                    code="CONFLICT",
                    message="Resource already exists or violates a uniqueness constraint",
                    request_id=_get_request_id(request),
                ),
            )
        if sqlstate in {"23503", "23514"}:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=build_error_payload(
                    code="CONSTRAINT_VIOLATION",
                    message="Request violates academic or relational constraints",
                    request_id=_get_request_id(request),
                ),
            )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="Internal server error",
                request_id=_get_request_id(request),
            ),
        )

    @application.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="Internal server error",
                request_id=_get_request_id(request),
            ),
        )

    @application.exception_handler(Exception)
    async def handle_unhandled_error(request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="Internal server error",
                request_id=_get_request_id(request),
            ),
        )
