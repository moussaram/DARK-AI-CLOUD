"""Erreurs normalisées, au format d'erreur OpenAI :
{"error": {"message", "type", "code", "request_id"}}"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging

from app.engines.base import EngineError

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400
    error_type = "invalid_request_error"
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class AuthenticationError(AppError):
    status_code = 401
    error_type = "authentication_error"
    code = "invalid_credentials"


class PermissionDeniedError(AppError):
    status_code = 403
    error_type = "permission_error"
    code = "forbidden"


class ServiceUnavailableError(AppError):
    status_code = 503
    error_type = "service_unavailable"
    code = "service_unavailable"


def error_body(request: Request, message: str, error_type: str, code: str) -> dict:
    return {
        "error": {
            "message": message,
            "type": error_type,
            "code": code,
            "request_id": getattr(request.state, "request_id", None),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=error_body(request, exc.message, exc.error_type, exc.code))

    @app.exception_handler(EngineError)
    async def _engine_error(request: Request, exc: EngineError):
        return JSONResponse(status_code=exc.status_code,
                            content=error_body(request, str(exc), "engine_error", exc.code))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(request, str(exc.detail), "invalid_request_error", f"http_{exc.status_code}"),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        fields = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return JSONResponse(status_code=422, content=error_body(request, fields, "invalid_request_error", "validation_error"))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.exception("Erreur non gérée (request_id=%s)", getattr(request.state, "request_id", None))
        return JSONResponse(status_code=500, content=error_body(request, "Erreur interne du serveur.", "server_error", "internal_error"))
