"""FastAPI application entrypoint for AgentProof."""

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


def _error_response(status_code: int, detail: str, error_code: str) -> JSONResponse:
    """Build a JSON response matching the standard AgentProof error envelope."""
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "error_code": error_code},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global handlers so all errors return `{ detail, error_code }`."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return _error_response(exc.status_code, exc.detail, exc.error_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        messages = [
            f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]
        detail = "; ".join(messages) if messages else "Request validation failed."
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail,
            "REQUEST_VALIDATION_ERROR",
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        code = "SERVICE_UNAVAILABLE" if exc.status_code == 503 else "HTTP_ERROR"
        return _error_response(exc.status_code, detail, code)


def create_app() -> FastAPI:
    """Create and configure the AgentProof FastAPI application."""
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    logger.info("AgentProof API initialized (prefix=%s)", settings.api_v1_prefix)
    return app


app = create_app()
