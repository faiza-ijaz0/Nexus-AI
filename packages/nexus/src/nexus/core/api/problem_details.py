"""RFC 9457 problem-details documents, independent of any web framework.

Every error response of the API is an ``application/problem+json`` document with the standard
members ``type``, ``title``, ``status``, ``detail`` and ``instance`` plus the extension members
``code`` (stable, machine-readable) and ``request_id`` (correlates with the logs). Problem
types are documented in ``docs/api/problems.md``; each ``type`` URI points at its section.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from nexus.core.api.asgi import Scope
from nexus.core.application.context import current_request_id

__all__ = [
    "INTERNAL_ERROR",
    "PROBLEM_CATALOG",
    "PROBLEM_MEDIA_TYPE",
    "PROBLEM_TYPE_BASE",
    "ProblemType",
    "http_problem_type",
    "problem_document",
    "route_template",
]

PROBLEM_MEDIA_TYPE = "application/problem+json"
PROBLEM_TYPE_BASE = "https://github.com/faiza-ijaz0/Nexus-AI/blob/main/docs/api/problems.md#"
_RESERVED_MEMBERS = frozenset(
    {"type", "title", "status", "detail", "instance", "code", "request_id"}
)


@dataclass(frozen=True, slots=True)
class ProblemType:
    """A documented problem type: stable code, HTTP status and short human-readable title."""

    code: str
    status: int
    title: str

    @property
    def uri(self) -> str:
        return PROBLEM_TYPE_BASE + self.code.replace("_", "-")


INTERNAL_ERROR = ProblemType("internal_error", 500, "Internal server error")

PROBLEM_CATALOG: Mapping[str, ProblemType] = {
    problem.code: problem
    for problem in (
        ProblemType("not_found", 404, "Resource not found"),
        ProblemType("conflict", 409, "Conflict"),
        ProblemType("invalid_input", 422, "Invalid input"),
        ProblemType("validation_failed", 422, "Request validation failed"),
        ProblemType("authentication_required", 401, "Authentication required"),
        ProblemType("permission_denied", 403, "Permission denied"),
        ProblemType("rate_limited", 429, "Too many requests"),
        ProblemType("dependency_unavailable", 503, "Service temporarily unavailable"),
        INTERNAL_ERROR,
    )
}


def http_problem_type(status: int) -> ProblemType:
    """Problem type for a bare HTTP error raised by routing or the framework.

    Statuses with a documented NEXUS problem type reuse it, so for example a missing route and
    a missing (or other tenant's) resource are indistinguishable (ADR-0002). Other statuses use
    ``about:blank`` semantics: the title is the standard reason phrase.
    """
    for problem in PROBLEM_CATALOG.values():
        if problem.status == status and problem.code not in {"invalid_input", "validation_failed"}:
            return problem
    try:
        phrase = HTTPStatus(status).phrase
        code = HTTPStatus(status).name.lower()
    except ValueError:
        phrase, code = "Error", "http_error"
    return ProblemType(code, status, phrase)


def route_template(scope: Scope) -> str | None:
    """Return the matched route template (e.g. ``/items/{item_id}``), if routing matched.

    Used as the problem ``instance`` instead of the raw path, which may contain user input
    (identifiers, tokens) that must not be echoed back in error documents.
    """
    path = getattr(scope.get("route"), "path", None)
    return path if isinstance(path, str) else None


def problem_document(
    problem: ProblemType,
    *,
    detail: str | None = None,
    instance: str | None = None,
    extensions: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a problem document. Extensions can never override the standard members."""
    is_documented = problem.code in PROBLEM_CATALOG
    document: dict[str, Any] = {
        "type": problem.uri if is_documented else "about:blank",
        "title": problem.title,
        "status": problem.status,
    }
    if detail:
        document["detail"] = detail
    if instance:
        document["instance"] = instance
    document["code"] = problem.code
    request_id = current_request_id()
    if request_id is not None:
        document["request_id"] = request_id
    for key, value in (extensions or {}).items():
        if key not in _RESERVED_MEMBERS:
            document[key] = value
    return document
