from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base domain/application error translated to the uniform API error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str, *, code: str = "not_found", details: Any = None) -> None:
        super().__init__(code, message, status_code=status.HTTP_404_NOT_FOUND, details=details)


class ValidationError(AppError):
    def __init__(self, message: str, *, code: str = "validation_error", details: Any = None) -> None:
        super().__init__(code, message, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, details=details)


class DatabaseUnavailableError(AppError):
    def __init__(self, message: str = "Database is currently unavailable", *, details: Any = None) -> None:
        super().__init__(
            "database_unavailable",
            message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


def get_request_id(request: Request) -> str:
    req_id = getattr(request.state, "request_id", None)
    if isinstance(req_id, str) and req_id:
        return req_id
    return str(uuid4())


def error_payload(code: str, message: str, request_id: str, details: Any = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        request_id = get_request_id(request)
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(exc.code, exc.message, request_id, exc.details),
            headers={"X-Request-ID": request_id},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = get_request_id(request)
        sanitized_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_payload("validation_error", "Request validation failed", request_id, sanitized_errors),
            headers={"X-Request-ID": request_id},
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = get_request_id(request)
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload("http_error", str(exc.detail), request_id),
            headers={"X-Request-ID": request_id},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        request_id = get_request_id(request)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload(
                "internal_error",
                "An unexpected internal error occurred",
                request_id,
            ),
            headers={"X-Request-ID": request_id},
        )
