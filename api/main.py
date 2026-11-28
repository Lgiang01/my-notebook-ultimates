from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.auth import PasswordAuthMiddleware
from api.routers import context_packs, exports, inbox, privacy, recipes, clipper, digest, podcast, notebooks,ocr
from my_notebook.config import Settings, get_settings
from my_notebook.database.repository import check_database_connection
from my_notebook.exceptions import ConfigurationError

DatabaseProbe = Callable[[Settings], Awaitable[None]]


def _safe_error_detail(exc: Exception) -> str:
    if isinstance(exc, ConfigurationError):
        return str(exc)
    return "The requested operation could not be completed."


def create_app(
    settings: Settings | None = None,
    database_probe: DatabaseProbe | None = None,
) -> FastAPI:
    active_settings = settings or get_settings()
    active_database_probe = database_probe or check_database_connection

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        security_errors = active_settings.security_errors()
        if security_errors:
            raise RuntimeError("; ".join(security_errors))

        if active_settings.encryption_key_is_placeholder:
            logger.warning(
                "MY_NOTEBOOK_ENCRYPTION_KEY is missing or still set to a placeholder. "
                "Credential storage must stay disabled until it is replaced."
            )

        if "*" in active_settings.cors_origins:
            logger.warning("CORS_ORIGINS is set to '*'. Keep this local-only.")

        yield

    app = FastAPI(
        title="My Notebook API",
        description="Local-first API for My Notebook.",
        lifespan=lifespan,
    )
    app.state.settings = active_settings

    allow_credentials = True
    if "*" in active_settings.cors_origins:
        allow_credentials = False

    app.add_middleware(PasswordAuthMiddleware, settings=active_settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )

    @app.exception_handler(ConfigurationError)
    async def configuration_exception_handler(
        _request: Request,
        exc: ConfigurationError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": _safe_error_detail(exc)})

    app.include_router(inbox.router, prefix="/api/inbox", tags=["inbox"])
    app.include_router(
        context_packs.router,
        prefix="/api/context-packs",
        tags=["context-packs"],
    )
    app.include_router(recipes.router, prefix="/api/recipes", tags=["recipes"])
    app.include_router(privacy.router, prefix="/api/privacy", tags=["privacy"])
    app.include_router(exports.router, prefix="/api/exports", tags=["exports"])
    app.include_router(clipper.router, prefix="/api/clipper", tags=["clipper"])
    app.include_router(digest.router, prefix="/api/digest", tags=["digest"])
    app.include_router(podcast.router, prefix="/api/podcast", tags=["podcast"])
    app.include_router(notebooks.router, prefix="/api/notebooks", tags=["notebooks"])
    app.include_router(ocr.router, prefix="/api")

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"message": "My Notebook API is running"}

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> JSONResponse:
        checks: dict[str, dict[str, str]] = {
            "config": {"status": "ok"},
            "database": {"status": "unknown"},
        }

        try:
            await active_database_probe(active_settings)
            checks["database"] = {"status": "ok"}
            status_code = 200
            status = "ok"
        except Exception:
            checks["database"] = {
                "status": "unavailable",
                "detail": "Database connection failed.",
            }
            status_code = 503
            status = "degraded"

        return JSONResponse(
            status_code=status_code,
            content={"status": status, "checks": checks},
        )

    @app.get("/api/config")
    async def public_config() -> dict[str, object]:
        return active_settings.public_config()

    return app


app = create_app()
