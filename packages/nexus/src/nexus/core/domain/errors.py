"""Typed domain errors.

Application code raises these to signal *expected* failures. They carry a stable
machine-readable ``code`` and a client-safe ``detail``; they know nothing about HTTP. The API
layer maps them to RFC 9457 problem responses (``nexus.core.api.problems``).

Rules:
    * ``detail`` and ``extensions`` are returned to clients: never put secrets, credentials,
      SQL, stack traces or another tenant's data in them.
    * Accessing another tenant's resource raises :class:`NotFoundError`, never
      :class:`PermissionDeniedError`, so resource existence is not disclosed (ADR-0002).
    * Unexpected failures are *not* modelled here; they propagate and become a generic 500.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar

__all__ = [
    "AuthenticationRequiredError",
    "ConflictError",
    "DependencyUnavailableError",
    "InvalidInputError",
    "NexusError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitedError",
]

type ExtensionValue = str | int | float | bool | None


class NexusError(Exception):
    """Base class for expected, client-reportable errors."""

    code: ClassVar[str] = "nexus_error"
    default_detail: ClassVar[str] = "The request could not be completed."

    def __init__(
        self,
        detail: str | None = None,
        *,
        extensions: Mapping[str, ExtensionValue] | None = None,
    ) -> None:
        self.detail = detail if detail is not None else self.default_detail
        self.extensions: Mapping[str, ExtensionValue] = MappingProxyType(dict(extensions or {}))
        super().__init__(self.detail)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(code={self.code!r}, detail={self.detail!r})"


class NotFoundError(NexusError):
    """The resource does not exist, or exists in another tenant (ADR-0002)."""

    code = "not_found"
    default_detail = "The requested resource was not found."


class ConflictError(NexusError):
    """The request conflicts with current state (e.g. optimistic-lock version mismatch)."""

    code = "conflict"
    default_detail = "The request conflicts with the current state of the resource."


class InvalidInputError(NexusError):
    """Input passed schema validation but violates a business rule."""

    code = "invalid_input"
    default_detail = "The request contains invalid input."


class AuthenticationRequiredError(NexusError):
    """The caller is not authenticated."""

    code = "authentication_required"
    default_detail = "Authentication is required."


class PermissionDeniedError(NexusError):
    """The authenticated caller lacks permission for an action within their own tenant."""

    code = "permission_denied"
    default_detail = "You do not have permission to perform this action."


class RateLimitedError(NexusError):
    """The caller exceeded a rate limit."""

    code = "rate_limited"
    default_detail = "Too many requests. Please retry later."

    def __init__(
        self,
        detail: str | None = None,
        *,
        retry_after_seconds: int | None = None,
        extensions: Mapping[str, ExtensionValue] | None = None,
    ) -> None:
        if retry_after_seconds is not None and retry_after_seconds < 0:
            raise ValueError("retry_after_seconds must be >= 0")
        self.retry_after_seconds = retry_after_seconds
        super().__init__(detail, extensions=extensions)


class DependencyUnavailableError(NexusError):
    """A required dependency (database, storage, model provider) is unavailable."""

    code = "dependency_unavailable"
    default_detail = "A required service is temporarily unavailable."
