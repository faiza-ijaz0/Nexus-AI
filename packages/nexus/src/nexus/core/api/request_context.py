"""Pure-ASGI middleware that binds a request ID and writes one access-log line per request.

* Accepts a client ``X-Request-ID`` only if it passes strict validation; otherwise a new
  UUIDv7-based ID is generated. The ID is bound in the execution context for the whole
  request and returned in the ``X-Request-ID`` response header (exactly once).
* The access log records method, matched route template (e.g. ``/items/{item_id}``), status
  and duration through the standard-library logger ``nexus.http``; the observability module
  renders it as structured JSON with redaction. The raw path and the query string are never
  logged, because both can carry identifiers, tokens or other user input; requests that match
  no route are logged with the fixed value ``unmatched``.
* Last-resort error boundary: an unhandled exception is logged (with redaction) and, if no
  response has started, answered with a generic RFC 9457 500 problem that still carries the
  request ID; exception text never reaches the client. If the response already started, the
  exception is re-raised so the server aborts the connection.
* Implemented as raw ASGI (not ``BaseHTTPMiddleware``) to avoid buffering and to keep it
  free of web-framework imports.
"""

from __future__ import annotations

import json
import logging
import time

from nexus.core.api.asgi import ASGIApp, Message, Receive, Scope, Send
from nexus.core.api.problem_details import (
    INTERNAL_ERROR,
    PROBLEM_MEDIA_TYPE,
    problem_document,
    route_template,
)
from nexus.core.application.context import is_valid_request_id, new_request_id, request_scope

__all__ = ["REQUEST_ID_HEADER", "UNMATCHED_ROUTE", "RequestContextMiddleware"]

REQUEST_ID_HEADER = "x-request-id"
UNMATCHED_ROUTE = "unmatched"
_REQUEST_ID_HEADER_BYTES = REQUEST_ID_HEADER.encode("ascii")
_access_logger = logging.getLogger("nexus.http")
_error_logger = logging.getLogger("nexus.api.errors")


def _incoming_request_id(scope: Scope) -> str | None:
    for name, value in scope.get("headers", ()):
        if name.lower() == _REQUEST_ID_HEADER_BYTES:
            candidate = value.decode("latin-1")
            return candidate if is_valid_request_id(candidate) else None
    return None


class RequestContextMiddleware:
    """Bind the request ID, set the response header and log the request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        request_id = _incoming_request_id(scope) or new_request_id()
        with request_scope(request_id):
            if scope["type"] == "websocket":
                await self.app(scope, receive, send)
                return
            await self._handle_http(scope, receive, send, request_id)

    async def _handle_http(
        self, scope: Scope, receive: Receive, send: Send, request_id: str
    ) -> None:
        started = time.perf_counter()
        status: int | None = None
        response_started = False
        header_value = request_id.encode("ascii")

        async def send_with_request_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = int(message["status"])
                headers = [
                    (name, value)
                    for name, value in message.get("headers", ())
                    if name.lower() != _REQUEST_ID_HEADER_BYTES
                ]
                headers.append((_REQUEST_ID_HEADER_BYTES, header_value))
                message = {**message, "headers": headers}
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            _error_logger.error("unhandled_exception", exc_info=exc)
            if response_started:
                raise
            await _send_internal_error(scope, send_with_request_id)
        finally:
            _access_logger.info(
                "http_request",
                extra={
                    "http_method": scope.get("method"),
                    # Read after the app ran: the router records the matched route in scope.
                    "http_route": route_template(scope) or UNMATCHED_ROUTE,
                    "http_status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 3),
                },
            )


async def _send_internal_error(scope: Scope, send: Send) -> None:
    document = problem_document(
        INTERNAL_ERROR,
        detail="An unexpected error occurred.",
        instance=route_template(scope),
    )
    body = json.dumps(document, separators=(",", ":")).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": INTERNAL_ERROR.status,
            "headers": [
                (b"content-type", PROBLEM_MEDIA_TYPE.encode("ascii")),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"cache-control", b"no-store"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
