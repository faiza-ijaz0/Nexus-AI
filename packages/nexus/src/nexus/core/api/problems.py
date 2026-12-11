"""FastAPI exception handlers producing RFC 9457 ``application/problem+json`` responses.

Mapping:
    * :class:`~nexus.core.domain.errors.NexusError` subclasses use their documented problem type
      and client-safe ``detail``; the base class (an unexpected-but-typed error) becomes a 500
      with a generic detail.
    * Request validation errors become 422 ``validation_failed`` with an ``errors`` list of
      ``{loc, msg, type}``; submitted input is never echoed.
    * Framework HTTP errors (unknown route, wrong method, ...) keep their status and headers.
    * Anything else is caught by :class:`~nexus.core.api.request_context.RequestContextMiddleware`
      and becomes a generic 500 problem.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
from starlette.types import ExceptionHandler

from nexus.core.api.problem_details import (
    INTERNAL_ERROR,
    PROBLEM_CATALOG,
    PROBLEM_MEDIA_TYPE,
    ProblemType,
    http_problem_type,
    problem_document,
    route_template,
)
from nexus.core.domain.errors import NexusError, NotFoundError, RateLimitedError

__all__ = ["ProblemResponse", "install_problem_handlers", "problem_type_for"]

_logger = logging.getLogger("nexus.api.errors")
_GENERIC_SERVER_DETAIL = "An unexpected error occurred."


class ProblemResponse(JSONResponse):
    media_type = PROBLEM_MEDIA_TYPE


def problem_type_for(error: NexusError) -> ProblemType:
    """Return the documented problem type for a domain error (500 for unknown codes)."""
    return PROBLEM_CATALOG.get(error.code, INTERNAL_ERROR)


def _respond(
    request: Request,
    problem: ProblemType,
    *,
    detail: str | None,
    extensions: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> ProblemResponse:
    document = problem_document(
        problem, detail=detail, instance=route_template(request.scope), extensions=extensions
    )
    return ProblemResponse(document, status_code=problem.status, headers=dict(headers or {}))


async def _handle_nexus_error(request: Request, exc: NexusError) -> ProblemResponse:
    problem = problem_type_for(exc)
    headers: dict[str, str] = {}
    if isinstance(exc, RateLimitedError) and exc.retry_after_seconds is not None:
        headers["Retry-After"] = str(exc.retry_after_seconds)
    if problem.status >= 500:
        _logger.error("request_failed", extra={"error_code": exc.code}, exc_info=exc)
    if problem is INTERNAL_ERROR:
        return _respond(request, problem, detail=_GENERIC_SERVER_DETAIL)
    return _respond(request, problem, detail=exc.detail, extensions=exc.extensions, headers=headers)


async def _handle_validation_error(
    request: Request, exc: RequestValidationError
) -> ProblemResponse:
    errors = [
        {
            "loc": [part for part in error.get("loc", ()) if isinstance(part, str | int)],
            "msg": str(error.get("msg", "")),
            "type": str(error.get("type", "")),
        }
        for error in exc.errors()
    ]
    return _respond(
        request,
        PROBLEM_CATALOG["validation_failed"],
        detail="The request is not valid.",
        extensions={"errors": errors},
    )


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> ProblemResponse:
    problem = http_problem_type(exc.status_code)
    detail: str | None
    if problem.code in PROBLEM_CATALOG:
        # Documented types use the domain wording, so a missing route and a missing (or other
        # tenant's) resource look identical (ADR-0002).
        detail = NotFoundError.default_detail if problem.code == "not_found" else None
    else:
        detail = exc.detail if exc.detail != problem.title else None
    return _respond(request, problem, detail=detail, headers=exc.headers)


def install_problem_handlers(app: FastAPI) -> None:
    """Register the problem-details exception handlers on ``app``."""
    # Starlette types handlers as taking Exception; each is only called for its own class.
    app.add_exception_handler(NexusError, cast(ExceptionHandler, _handle_nexus_error))
    app.add_exception_handler(
        RequestValidationError, cast(ExceptionHandler, _handle_validation_error)
    )
    app.add_exception_handler(
        StarletteHTTPException, cast(ExceptionHandler, _handle_http_exception)
    )
