"""FastAPI application factory: the composition root of the API process."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from fastapi import FastAPI

from nexus.core.api import health
from nexus.core.api.problems import install_problem_handlers
from nexus.core.api.request_context import RequestContextMiddleware
from nexus.core.infrastructure.settings import Settings

__all__ = ["create_app"]


def _package_version() -> str:
    try:
        return version("nexus-api")
    except PackageNotFoundError:  # pragma: no cover - only when run from an unbuilt tree
        return "0.0.0"


def create_app(settings: Settings) -> FastAPI:
    """Build the API application. Performs no I/O and starts nothing."""
    interactive_docs = settings.env != "production"
    app = FastAPI(
        title="NEXUS AI API",
        version=_package_version(),
        docs_url="/docs" if interactive_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if interactive_docs else None,
    )
    app.state.settings = settings
    install_problem_handlers(app)
    app.include_router(health.router)
    # Added last, so it is the outermost user middleware: every request (including errors
    # raised by inner middleware) gets a request ID and an access-log line.
    app.add_middleware(RequestContextMiddleware)
    return app
