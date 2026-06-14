#!/usr/bin/env python3
"""Run the My Notebook FastAPI server for local development."""

import sys
from pathlib import Path

import uvicorn

from my_notebook.config import Settings


def main() -> int:
    settings = Settings.from_env()
    security_errors = settings.security_errors()
    if security_errors:
        for error in security_errors:
            print(f"Configuration error: {error}", file=sys.stderr)
        return 1

    current_dir = Path(__file__).parent
    print(f"Starting My Notebook API on {settings.api_host}:{settings.api_port}")
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        reload_dirs=[str(current_dir)] if settings.api_reload else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

