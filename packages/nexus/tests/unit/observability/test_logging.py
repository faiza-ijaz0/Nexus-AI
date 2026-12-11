"""Tests for structured logging configuration and sensitive-data redaction."""

import io
import json
import logging
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
import structlog
from pydantic import SecretStr

from nexus.core.application.context import request_scope
from nexus.observability.infrastructure.logging import (
    REDACTED,
    configure_logging,
    redact_sensitive,
    reset_logging,
)

# Clearly fake values used only to prove they never reach the output. Built at runtime so
# secret scanners do not mistake literals for credentials.
FAKE = "-".join(("fake", "value", "not", "real", "91ab"))
FAKE_TOKEN = "".join(("eyFAKE", "tokenNOTreal", "0123456789"))


@pytest.fixture
def log_stream() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(level="DEBUG", log_format="json", stream=stream)
    yield stream
    reset_logging()


def _lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


# --------------------------------------------------------------------------- redaction unit


def _redact(event: dict[str, Any]) -> dict[str, Any]:
    return dict(redact_sensitive(None, "info", event))


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "db_password",
        "DB_APP_PASSWORD",
        "passwd",
        "pwd",
        "secret",
        "client_secret",
        "token",
        "access_token",
        "refresh-token",
        "authorization",
        "Authorization",
        "auth",
        "cookie",
        "set-cookie",
        "session",
        "api_key",
        "apiKey",
        "x-api-key",
        "private_key",
        "credentials",
        "dsn",
        "connection_string",
        "signature",
    ],
)
def test_sensitive_keys_are_redacted(key: str) -> None:
    assert _redact({"event": "x", key: FAKE})[key] == REDACTED


@pytest.mark.parametrize("key", ["author", "status", "user_id", "path", "tokenizer_name"])
def test_ordinary_keys_are_kept(key: str) -> None:
    assert _redact({"event": "x", key: "visible"})[key] == "visible"


def test_nested_structures_are_redacted() -> None:
    event = {
        "event": "x",
        "request": {"headers": {"Authorization": FAKE, "accept": "json"}},
        "items": [{"password": FAKE}, ("tuple", {"token": FAKE})],
    }
    rendered = json.dumps(_redact(event))
    assert FAKE not in rendered
    assert "json" in rendered


def test_secret_objects_are_redacted_under_any_key() -> None:
    assert _redact({"event": "x", "value": SecretStr(FAKE)})["value"] == REDACTED


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        (f"postgresql+psycopg://nexus_app:{FAKE}@127.0.0.1:5432/nexus_dev", "nexus_app"),
        (f"redis://user:{FAKE}@localhost:6379/0", "localhost"),
        (f"Authorization: Bearer {FAKE_TOKEN}", "Authorization"),
        (f"basic {FAKE_TOKEN}", "basic"),
        (f"connect failed: password={FAKE} host=127.0.0.1", "host=127.0.0.1"),
        (f'retry with token: "{FAKE}"', "retry with"),
        (f"?api_key={FAKE}&page=2", "page=2"),
    ],
)
def test_secrets_inside_free_text_are_masked(text: str, kept: str) -> None:
    result = _redact({"event": text})["event"]
    assert FAKE not in result
    assert FAKE_TOKEN not in result
    assert REDACTED in result
    assert kept in result


def test_internal_keys_are_left_untouched() -> None:
    marker = object()
    assert _redact({"event": "x", "_record": marker})["_record"] is marker


def test_excessive_nesting_is_truncated() -> None:
    deep: dict[str, Any] = {"leaf": FAKE}
    for _ in range(20):
        deep = {"level": deep}
    rendered = json.dumps(_redact({"event": "x", "deep": deep}))
    assert "[TRUNCATED]" in rendered


# --------------------------------------------------------------------------- pipeline


def test_structlog_events_render_as_json_with_metadata(log_stream: io.StringIO) -> None:
    structlog.get_logger("nexus.test").info("something_happened", items=3)
    [line] = _lines(log_stream)
    assert line["event"] == "something_happened"
    assert line["items"] == 3
    assert line["level"] == "info"
    assert line["logger"] == "nexus.test"
    timestamp = datetime.fromisoformat(line["timestamp"])
    assert timestamp.utcoffset() is not None
    assert timestamp.utcoffset().total_seconds() == 0  # type: ignore[union-attr]


def test_request_id_is_added_inside_request_scope(log_stream: io.StringIO) -> None:
    logger = structlog.get_logger("nexus.test")
    with request_scope("request-ctx-001"):
        logger.info("inside")
    logger.info("outside")
    inside, outside = _lines(log_stream)
    assert inside["request_id"] == "request-ctx-001"
    assert "request_id" not in outside


def test_stdlib_records_render_as_json_with_extras_and_redaction(
    log_stream: io.StringIO,
) -> None:
    with request_scope("request-ctx-002"):
        logging.getLogger("nexus.http").info(
            "http_request", extra={"http_status": 200, "authorization": FAKE}
        )
    [line] = _lines(log_stream)
    assert line["event"] == "http_request"
    assert line["http_status"] == 200
    assert line["authorization"] == REDACTED
    assert line["request_id"] == "request-ctx-002"
    assert line["logger"] == "nexus.http"
    assert FAKE not in log_stream.getvalue()


def test_structlog_keyword_secrets_never_reach_output(log_stream: io.StringIO) -> None:
    structlog.get_logger().warning(
        f"login failed password={FAKE}", password=FAKE, settings=SecretStr(FAKE)
    )
    assert FAKE not in log_stream.getvalue()


def test_exception_tracebacks_are_rendered_and_scrubbed(log_stream: io.StringIO) -> None:
    def fail() -> None:
        raise ConnectionError(f"cannot reach postgresql://nexus_app:{FAKE}@127.0.0.1:5432/db")

    try:
        fail()
    except ConnectionError:
        structlog.get_logger().exception("db_unreachable")
        logging.getLogger("nexus.stdlib").exception("db_unreachable_stdlib")

    output = log_stream.getvalue()
    assert FAKE not in output
    first, second = _lines(log_stream)
    for line in (first, second):
        assert "ConnectionError" in line["exception"]
        assert REDACTED in line["exception"]


def test_level_filtering(log_stream: io.StringIO) -> None:
    configure_logging(level="WARNING", log_format="json", stream=log_stream)
    logger = structlog.get_logger("nexus.test")
    logger.info("hidden")
    logger.warning("shown")
    assert [line["event"] for line in _lines(log_stream)] == ["shown"]


def test_configure_is_idempotent(log_stream: io.StringIO) -> None:
    configure_logging(level="DEBUG", log_format="json", stream=log_stream)
    configure_logging(level="DEBUG", log_format="json", stream=log_stream)
    structlog.get_logger().info("once")
    assert len(_lines(log_stream)) == 1
    nexus_handlers = [
        h for h in logging.getLogger().handlers if getattr(h, "_nexus_logging_handler", False)
    ]
    assert len(nexus_handlers) == 1


def test_console_format_renders_plain_text() -> None:
    stream = io.StringIO()
    configure_logging(level="INFO", log_format="console", stream=stream)
    try:
        structlog.get_logger("nexus.test").info("console_event", password=FAKE)
    finally:
        reset_logging()
    output = stream.getvalue()
    assert "console_event" in output
    assert FAKE not in output
    with pytest.raises(json.JSONDecodeError):
        json.loads(output.splitlines()[0])


def test_uvicorn_loggers_propagate_and_access_log_is_quiet(log_stream: io.StringIO) -> None:
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        framework_logger = logging.getLogger(name)
        assert framework_logger.propagate
        assert framework_logger.handlers == []
    logging.getLogger("uvicorn.access").info("GET /?token=x 200")
    logging.getLogger("uvicorn.error").warning("server_warning")
    assert [line["event"] for line in _lines(log_stream)] == ["server_warning"]


def test_reset_removes_handler() -> None:
    configure_logging(stream=io.StringIO())
    reset_logging()
    assert not any(
        getattr(h, "_nexus_logging_handler", False) for h in logging.getLogger().handlers
    )
