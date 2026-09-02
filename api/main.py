from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.auth import PasswordAuthMiddleware
from api.routers import (
    context_packs,
    exports,
    inbox,
    privacy,
    recipes,
    clipper,
    digest,
    podcast,
    notebooks,
    ocr,
    search,
    transformations,
    source_chat,
    sources,
    notes,
    languages,
    commands,
    context,
    insights,
    episode_profiles,
    speaker_profiles,
    chat,
    models,
    settings as settings_router,
    credentials,
    embedding,
    embedding_rebuild,
    agent_workflows,
)
from my_notebook.config import Settings, get_settings
from my_notebook.database.async_migrate import MigrationManager
from my_notebook.database.repository import check_database_connection
from my_notebook.exceptions import ConfigurationError

DatabaseProbe = Callable[[Settings], Awaitable[None]]
MigrationRunner = Callable[[Settings], Awaitable[None]]


async def _run_pending_migrations(settings: Settings) -> None:
    await MigrationManager(settings=settings).apply_pending()


def _safe_error_detail(exc: Exception) -> str:
    if isinstance(exc, ConfigurationError):
        return str(exc)
    return "The requested operation could not be completed."


def create_app(
    settings: Settings | None = None,
    database_probe: DatabaseProbe | None = None,
    migration_runner: MigrationRunner | None = None,
) -> FastAPI:
    active_settings = settings or get_settings()
    active_database_probe = database_probe or check_database_connection
    active_migration_runner = migration_runner or _run_pending_migrations

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        security_errors = active_settings.security_errors()
        if security_errors:
            raise RuntimeError("; ".join(security_errors))

        await active_migration_runner(active_settings)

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
    app.include_router(podcast.router, prefix="/api/podcasts", tags=["podcasts"])
    app.include_router(notebooks.router, prefix="/api/notebooks", tags=["notebooks"])
    app.include_router(ocr.router, prefix="/api", tags=["ocr"])
    app.include_router(search.router, prefix="/api", tags=["search"])
    app.include_router(transformations.router, prefix="/api", tags=["transformations"])
    app.include_router(source_chat.router, prefix="/api", tags=["source-chat"])
    app.include_router(sources.router, prefix="/api", tags=["sources"])
    app.include_router(notes.router, prefix="/api", tags=["notes"])
    app.include_router(languages.router, prefix="/api", tags=["languages"])
    app.include_router(commands.router, prefix="/api", tags=["commands"])
    app.include_router(context.router, prefix="/api", tags=["context"])
    app.include_router(insights.router, prefix="/api", tags=["insights"])
    app.include_router(
        episode_profiles.router, prefix="/api", tags=["episode-profiles"]
    )
    app.include_router(
        speaker_profiles.router, prefix="/api", tags=["speaker-profiles"]
    )
    app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
    app.include_router(models.router, prefix="/api/models", tags=["models"])
    app.include_router(settings_router.router, prefix="/api/settings", tags=["settings"])
    app.include_router(credentials.router, prefix="/api", tags=["credentials"])
    app.include_router(embedding.router, prefix="/api", tags=["embedding"])
    app.include_router(
        embedding_rebuild.router, prefix="/api/embeddings", tags=["embeddings"]
    )
    app.include_router(
        agent_workflows.router,
        prefix="/api/agent-workflows",
        tags=["agent-workflows"],
    )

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
