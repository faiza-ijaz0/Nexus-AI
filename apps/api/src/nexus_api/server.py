"""Server entry point (``nexus-api``): load settings, configure logging, serve with uvicorn.

Windows: psycopg's async mode does not support the default ``ProactorEventLoop``, so the
server always runs on a ``SelectorEventLoop`` there, passed to :func:`asyncio.run` through
``loop_factory`` (no global event-loop policy is changed).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable

import uvicorn
from pydantic import ValidationError

from nexus.core.infrastructure.settings import Settings, load_settings
from nexus.observability.infrastructure.logging import configure_logging
from nexus_api.app import create_app

__all__ = ["build_config", "event_loop_factory", "main"]

_logger = logging.getLogger("nexus.api")


def event_loop_factory(platform: str = sys.platform) -> Callable[[], asyncio.AbstractEventLoop]:
    """Return the event-loop constructor for ``platform``."""
    if platform == "win32":
        return asyncio.SelectorEventLoop
    return asyncio.new_event_loop


def build_config(settings: Settings) -> uvicorn.Config:
    """uvicorn configuration: our logging, no server header, no proxy trust, no reload."""
    return uvicorn.Config(
        create_app(settings),
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,  # logging is configured by configure_logging()
        access_log=False,  # RequestContextMiddleware writes the access log
        server_header=False,
        proxy_headers=False,
        lifespan="on",
    )


def main() -> int:
    """Run the API server until interrupted. Returns a process exit code."""
    try:
        settings = load_settings()
    except ValidationError as exc:
        # Messages only: inputs are hidden (hide_input_in_errors), so no secret is printed.
        print(f"nexus-api: invalid configuration\n{exc}", file=sys.stderr)  # noqa: T201
        return 2

    configure_logging(level=settings.log_level, log_format=settings.log_format)
    server = uvicorn.Server(build_config(settings))
    _logger.info(
        "api_starting",
        extra={"env": settings.env, "host": settings.api_host, "port": settings.api_port},
    )
    asyncio.run(server.serve(), loop_factory=event_loop_factory())
    return 0
