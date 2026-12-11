"""Execution context carried in context variables.

Holds the correlation ``request_id`` for the current request (and, later, job). Tenant and
user identifiers join this context in M2. Values live in :mod:`contextvars`, so they are
isolated per asyncio task and per thread and never leak between concurrent requests.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from nexus.core.domain.ids import new_id

__all__ = [
    "context_snapshot",
    "current_request_id",
    "is_valid_request_id",
    "new_request_id",
    "request_scope",
]

# 8-128 characters, starting with an alphanumeric; covers UUIDs and common tracing IDs while
# rejecting whitespace, control characters and anything usable for log or header injection.
_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{7,127}")

_request_id: ContextVar[str | None] = ContextVar("nexus_request_id", default=None)


def is_valid_request_id(value: str) -> bool:
    """Return True if ``value`` is acceptable as a client-supplied request ID."""
    return _REQUEST_ID_PATTERN.fullmatch(value) is not None


def new_request_id() -> str:
    """Return a new, time-ordered request ID."""
    return str(new_id())


def current_request_id() -> str | None:
    """Return the request ID bound to the current context, if any."""
    return _request_id.get()


@contextmanager
def request_scope(request_id: str) -> Iterator[str]:
    """Bind ``request_id`` for the duration of the ``with`` block."""
    if not is_valid_request_id(request_id):
        raise ValueError("invalid request ID")
    token = _request_id.set(request_id)
    try:
        yield request_id
    finally:
        _request_id.reset(token)


def context_snapshot() -> dict[str, str]:
    """Return the bound context values (for log enrichment)."""
    request_id = _request_id.get()
    return {"request_id": request_id} if request_id is not None else {}
