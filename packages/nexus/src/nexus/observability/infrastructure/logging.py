"""Structured logging with structlog, execution context and sensitive-data redaction.

One pipeline renders both structlog loggers and standard-library loggers (application code,
uvicorn, and later SQLAlchemy) as JSON lines (or human-readable console lines), enriched with
the current request ID and passed through :func:`redact_sensitive` (PROJECT_PLAN.md §11-§12).

Redaction is defense in depth, not a licence to log secrets:
    * values under sensitive keys (``password``, ``token``, ``authorization``, ``cookie``,
      ``api_key``, ...) are replaced, at any nesting depth;
    * secret objects (anything exposing ``get_secret_value``, e.g. ``SecretStr``) are replaced;
    * inside every string, including the message and formatted exceptions, credentials in
      URLs, ``Bearer``/``Basic`` tokens and ``password=...``-style pairs are masked.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import Mapping
from typing import Any, Literal, TextIO

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

from nexus.core.application.context import context_snapshot

__all__ = ["REDACTED", "configure_logging", "redact_sensitive", "reset_logging"]

REDACTED = "[REDACTED]"
_MAX_DEPTH = 8

_SENSITIVE_TOKENS = frozenset(
    {
        "auth",
        "authorization",
        "cookie",
        "cookies",
        "credential",
        "credentials",
        "dsn",
        "passphrase",
        "passwd",
        "password",
        "pwd",
        "secret",
        "session",
        "signature",
        "token",
    }
)
_SENSITIVE_COMPOUNDS = (
    "accesskey",
    "apikey",
    "clientsecret",
    "connectionstring",
    "privatekey",
    "secretkey",
    "setcookie",
)
_TOKEN_SPLIT = re.compile(r"[^a-z0-9]+")

_URL_CREDENTIALS = re.compile(r"(?P<prefix>[a-zA-Z][a-zA-Z0-9+.-]*://[^\s:/@]+:)[^\s@/]+@")
_AUTH_SCHEME = re.compile(r"(?i)\b(?P<scheme>bearer|basic)\s+[A-Za-z0-9._~+/=-]{4,}")
_KEY_VALUE = re.compile(
    r"(?i)\b(?P<key>password|passwd|pwd|secret|token|api[_-]?key)"
    r"(?P<sep>\s*[=:]\s*)(?P<value>\"[^\"]*\"|'[^']*'|[^\s,;&\"']+)"
)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    if any(token in _SENSITIVE_TOKENS for token in _TOKEN_SPLIT.split(lowered)):
        return True
    compact = _TOKEN_SPLIT.sub("", lowered)
    return any(compound in compact for compound in _SENSITIVE_COMPOUNDS)


def _scrub_text(text: str) -> str:
    text = _URL_CREDENTIALS.sub(rf"\g<prefix>{REDACTED}@", text)
    text = _AUTH_SCHEME.sub(rf"\g<scheme> {REDACTED}", text)
    return _KEY_VALUE.sub(rf"\g<key>\g<sep>{REDACTED}", text)


def _scrub(value: Any, depth: int) -> Any:
    if depth > _MAX_DEPTH:
        return "[TRUNCATED]"
    if hasattr(value, "get_secret_value"):
        return REDACTED
    if isinstance(value, str):
        return _scrub_text(value)
    if isinstance(value, Mapping):
        return {
            key: REDACTED
            if isinstance(key, str) and _is_sensitive_key(key)
            else _scrub(item, depth + 1)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple | set | frozenset):
        return [_scrub(item, depth + 1) for item in value]
    return value


def redact_sensitive(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """structlog processor masking secrets in keys, secret objects and free text."""
    return {
        key: value
        if key.startswith("_")  # structlog/stdlib internals such as _record
        else REDACTED
        if _is_sensitive_key(key)
        else _scrub(value, 1)
        for key, value in event_dict.items()
    }


def _add_execution_context(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    for key, value in context_snapshot().items():
        event_dict.setdefault(key, value)
    return event_dict


_NEXUS_HANDLER_FLAG = "_nexus_logging_handler"
_FRAMEWORK_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def _shared_processors() -> list[Processor]:
    return [
        structlog.contextvars.merge_contextvars,
        _add_execution_context,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.ExtraAdder(),
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        # Render exceptions to text *before* redaction so tracebacks are scrubbed too.
        structlog.processors.format_exc_info,
        redact_sensitive,
    ]


def configure_logging(
    level: str = "INFO",
    log_format: Literal["json", "console"] = "json",
    stream: TextIO | None = None,
) -> None:
    """Configure structlog and the stdlib root logger. Safe to call more than once."""
    shared = _shared_processors()
    renderer: Processor = (
        structlog.processors.JSONRenderer()
        if log_format == "json"
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, renderer],
    )
    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(formatter)
    setattr(handler, _NEXUS_HANDLER_FLAG, True)

    root = logging.getLogger()
    _remove_nexus_handlers(root)
    root.addHandler(handler)
    root.setLevel(level.upper())

    for name in _FRAMEWORK_LOGGERS:
        framework_logger = logging.getLogger(name)
        framework_logger.handlers.clear()
        framework_logger.propagate = True
    # The request-context middleware writes the access log (route template only, never the
    # raw path or query string), so uvicorn's own access log is silenced.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def _remove_nexus_handlers(logger: logging.Logger) -> None:
    for existing in list(logger.handlers):
        if getattr(existing, _NEXUS_HANDLER_FLAG, False):
            logger.removeHandler(existing)
            existing.close()


def reset_logging() -> None:
    """Remove the NEXUS handler and restore structlog defaults (used by tests)."""
    _remove_nexus_handlers(logging.getLogger())
    structlog.reset_defaults()
