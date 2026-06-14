from __future__ import annotations

from hmac import compare_digest
from typing import Sequence

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from my_notebook.config import Settings, get_settings


DEFAULT_PUBLIC_PATHS = (
    "/",
    "/health",
    "/ready",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/api/config",
)


class PasswordAuthMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        settings: Settings | None = None,
        public_paths: Sequence[str] | None = None,
    ) -> None:
        super().__init__(app)
        self.settings = settings or get_settings()
        self.public_paths = tuple(public_paths or DEFAULT_PUBLIC_PATHS)

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if request.url.path in self.public_paths:
            return await call_next(request)

        if self.settings.password is None:
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing authorization header"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            scheme, credentials = auth_header.split(" ", 1)
        except ValueError:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid authorization header format"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        if scheme.lower() != "bearer":
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid authorization scheme"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        if request.url.path == "/api/clipper/ingest":
            if not (
                compare_digest(credentials, self.settings.password)
                or compare_digest(credentials, self.settings.clipper_token)
            ):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid password or clipper token"},
                    headers={"WWW-Authenticate": "Bearer"},
                )
        else:
            if not compare_digest(credentials, self.settings.password):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid password"},
                    headers={"WWW-Authenticate": "Bearer"},
                )

        return await call_next(request)

