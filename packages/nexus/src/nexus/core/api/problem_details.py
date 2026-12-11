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


# Code and title for every standard 4xx/5xx status, pinned to the RFC 9110 names (and the IANA
# registry for statuses outside RFC 9110). They are deliberately not derived from
# ``http.HTTPStatus``: Python 3.13 renamed 413, 414, 416 and 422 to their RFC 9110 names (for
# example UNPROCESSABLE_ENTITY became UNPROCESSABLE_CONTENT), so a derived ``code`` would differ
# between supported Python versions and break API clients that branch on it.
_HTTP_ERROR_NAMES: Mapping[int, tuple[str, str]] = {
    400: ("bad_request", "Bad Request"),
    401: ("unauthorized", "Unauthorized"),
    402: ("payment_required", "Payment Required"),
    403: ("forbidden", "Forbidden"),
    404: ("not_found", "Not Found"),
    405: ("method_not_allowed", "Method Not Allowed"),
    406: ("not_acceptable", "Not Acceptable"),
    407: ("proxy_authentication_required", "Proxy Authentication Required"),
    408: ("request_timeout", "Request Timeout"),
    409: ("conflict", "Conflict"),
    410: ("gone", "Gone"),
    411: ("length_required", "Length Required"),
    412: ("precondition_failed", "Precondition Failed"),
    413: ("content_too_large", "Content Too Large"),
    414: ("uri_too_long", "URI Too Long"),
    415: ("unsupported_media_type", "Unsupported Media Type"),
    416: ("range_not_satisfiable", "Range Not Satisfiable"),
    417: ("expectation_failed", "Expectation Failed"),
    418: ("im_a_teapot", "I'm a Teapot"),
    421: ("misdirected_request", "Misdirected Request"),
    422: ("unprocessable_content", "Unprocessable Content"),
    423: ("locked", "Locked"),
    424: ("failed_dependency", "Failed Dependency"),
    425: ("too_early", "Too Early"),
    426: ("upgrade_required", "Upgrade Required"),
    428: ("precondition_required", "Precondition Required"),
    429: ("too_many_requests", "Too Many Requests"),
    431: ("request_header_fields_too_large", "Request Header Fields Too Large"),
    451: ("unavailable_for_legal_reasons", "Unavailable For Legal Reasons"),
    500: ("internal_server_error", "Internal Server Error"),
    501: ("not_implemented", "Not Implemented"),
    502: ("bad_gateway", "Bad Gateway"),
    503: ("service_unavailable", "Service Unavailable"),
    504: ("gateway_timeout", "Gateway Timeout"),
    505: ("http_version_not_supported", "HTTP Version Not Supported"),
    506: ("variant_also_negotiates", "Variant Also Negotiates"),
    507: ("insufficient_storage", "Insufficient Storage"),
    508: ("loop_detected", "Loop Detected"),
    510: ("not_extended", "Not Extended"),
    511: ("network_authentication_required", "Network Authentication Required"),
}


def http_problem_type(status: int) -> ProblemType:
    """Problem type for a bare HTTP error raised by routing or the framework.

    Statuses with a documented NEXUS problem type reuse it, so for example a missing route and
    a missing (or other tenant's) resource are indistinguishable (ADR-0002). Other statuses use
    ``about:blank`` semantics: the title is the RFC 9110 reason phrase and the code its
    snake-case name, identical on every supported Python version.
    """
    for problem in PROBLEM_CATALOG.values():
        if problem.status == status and problem.code not in {"invalid_input", "validation_failed"}:
            return problem
    if status in _HTTP_ERROR_NAMES:
        code, phrase = _HTTP_ERROR_NAMES[status]
        return ProblemType(code, status, phrase)
    try:
        # Only non-error (1xx-3xx) statuses reach this point; none was renamed between versions.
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
