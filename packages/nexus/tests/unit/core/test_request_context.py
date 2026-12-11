"""Tests for the execution context and the request-context ASGI middleware."""

import asyncio
import json
import logging
from typing import Any

import pytest

from nexus.core.api.asgi import Message, Receive, Scope, Send
from nexus.core.api.request_context import (
    REQUEST_ID_HEADER,
    UNMATCHED_ROUTE,
    RequestContextMiddleware,
)
from nexus.core.application.context import (
    context_snapshot,
    current_request_id,
    is_valid_request_id,
    new_request_id,
    request_scope,
)
from nexus.core.domain.ids import is_uuid7

VALID_ID = "client-req-0001"

# --------------------------------------------------------------------------- context


@pytest.mark.parametrize(
    "value",
    ["abcdefgh", "0190a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b", "trace:span.1_2-3", "a" * 128],
)
def test_valid_request_ids(value: str) -> None:
    assert is_valid_request_id(value)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "short",
        "a" * 129,
        "-leading-dash",
        "has space here",
        "line\r\nX-Injected: 1",
        "tab\there-1234",
        'quote"here1234',
        "unicode-é-12345",
        "brace{1234567}",
    ],
)
def test_invalid_request_ids(value: str) -> None:
    assert not is_valid_request_id(value)


def test_new_request_id_is_valid_uuid7() -> None:
    import uuid

    value = new_request_id()
    assert is_valid_request_id(value)
    assert is_uuid7(uuid.UUID(value))


def test_request_scope_binds_and_resets() -> None:
    assert current_request_id() is None
    assert context_snapshot() == {}
    with request_scope(VALID_ID) as bound:
        assert bound == VALID_ID
        assert current_request_id() == VALID_ID
        assert context_snapshot() == {"request_id": VALID_ID}
    assert current_request_id() is None


def test_request_scope_resets_after_exception() -> None:
    with pytest.raises(RuntimeError), request_scope(VALID_ID):
        raise RuntimeError("boom")
    assert current_request_id() is None


def test_request_scope_rejects_invalid_ids() -> None:
    with pytest.raises(ValueError, match="invalid request ID"), request_scope("bad id"):
        pass


def test_nested_scopes_restore_outer_value() -> None:
    with request_scope(VALID_ID):
        with request_scope("inner-request-01"):
            assert current_request_id() == "inner-request-01"
        assert current_request_id() == VALID_ID


# --------------------------------------------------------------------------- middleware


def _http_scope(headers: list[tuple[bytes, bytes]] | None = None, **extra: Any) -> Scope:
    scope: Scope = {
        "type": "http",
        "method": "GET",
        "path": "/items/user-supplied-path-value-42",
        "query_string": b"token=should-not-be-logged",
        "headers": headers or [],
    }
    scope.update(extra)
    return scope


async def _no_body() -> Message:
    return {"type": "http.request", "body": b"", "more_body": False}


class _Recorder:
    def __init__(self) -> None:
        self.messages: list[Message] = []

    async def __call__(self, message: Message) -> None:
        self.messages.append(message)

    def response_headers(self) -> list[tuple[bytes, bytes]]:
        start = next(m for m in self.messages if m["type"] == "http.response.start")
        return list(start["headers"])


def _app_returning(
    status: int = 200, headers: list[tuple[bytes, bytes]] | None = None
) -> tuple[Any, list[str | None]]:
    seen: list[str | None] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        seen.append(current_request_id())
        await send({"type": "http.response.start", "status": status, "headers": headers or []})
        await send({"type": "http.response.body", "body": b"ok"})

    return app, seen


def _run(middleware: RequestContextMiddleware, scope: Scope) -> _Recorder:
    recorder = _Recorder()
    asyncio.run(middleware(scope, _no_body, recorder))
    return recorder


def _request_id_headers(recorder: _Recorder) -> list[bytes]:
    return [v for k, v in recorder.response_headers() if k == REQUEST_ID_HEADER.encode()]


def test_generates_request_id_when_absent() -> None:
    app, seen = _app_returning()
    recorder = _run(RequestContextMiddleware(app), _http_scope())
    [value] = _request_id_headers(recorder)
    assert seen == [value.decode()]
    assert is_valid_request_id(value.decode())
    assert current_request_id() is None  # reset after the request


def test_preserves_valid_incoming_request_id() -> None:
    app, seen = _app_returning()
    recorder = _run(
        RequestContextMiddleware(app), _http_scope([(b"X-Request-ID", VALID_ID.encode())])
    )
    assert _request_id_headers(recorder) == [VALID_ID.encode()]
    assert seen == [VALID_ID]


@pytest.mark.parametrize(
    "incoming", [b"bad id", b"x\r\nSet-Cookie: a=b", b"short", b"\xff\xfe-invalid-bytes"]
)
def test_replaces_invalid_incoming_request_id(incoming: bytes) -> None:
    app, seen = _app_returning()
    recorder = _run(RequestContextMiddleware(app), _http_scope([(b"x-request-id", incoming)]))
    [value] = _request_id_headers(recorder)
    assert value != incoming
    assert is_valid_request_id(value.decode())
    assert seen == [value.decode()]


def test_response_carries_exactly_one_request_id_header() -> None:
    app, _ = _app_returning(headers=[(b"x-request-id", b"set-by-the-app-1"), (b"x-a", b"1")])
    recorder = _run(
        RequestContextMiddleware(app), _http_scope([(b"x-request-id", VALID_ID.encode())])
    )
    assert _request_id_headers(recorder) == [VALID_ID.encode()]
    assert (b"x-a", b"1") in recorder.response_headers()


def test_lifespan_scope_passes_through_without_context() -> None:
    seen: list[str | None] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        seen.append(current_request_id())

    recorder = _Recorder()
    asyncio.run(RequestContextMiddleware(app)({"type": "lifespan"}, _no_body, recorder))
    assert seen == [None]
    assert recorder.messages == []


def test_websocket_scope_gets_request_context() -> None:
    seen: list[str | None] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        seen.append(current_request_id())

    scope: Scope = {"type": "websocket", "path": "/ws", "headers": []}
    asyncio.run(RequestContextMiddleware(app)(scope, _no_body, _Recorder()))
    assert seen[0] is not None
    assert is_valid_request_id(seen[0])


def test_concurrent_requests_keep_their_own_ids() -> None:
    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        before = current_request_id()
        await asyncio.sleep(0.01)  # interleave with the other request
        assert current_request_id() == before
        await send({"type": "http.response.start", "status": 200, "headers": [(b"x-seen", before)]})
        await send({"type": "http.response.body", "body": b""})

    async def app_bytes(scope: Scope, receive: Receive, send: Send) -> None:
        async def encode(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [
                    (k, v.encode() if isinstance(v, str) else v) for k, v in message["headers"]
                ]
            await send(message)

        await app(scope, receive, encode)

    middleware = RequestContextMiddleware(app_bytes)

    async def both() -> tuple[_Recorder, _Recorder]:
        first, second = _Recorder(), _Recorder()
        await asyncio.gather(
            middleware(_http_scope([(b"x-request-id", b"request-aaaa-1")]), _no_body, first),
            middleware(_http_scope([(b"x-request-id", b"request-bbbb-2")]), _no_body, second),
        )
        return first, second

    first, second = asyncio.run(both())
    assert dict(first.response_headers())[b"x-seen"] == b"request-aaaa-1"
    assert dict(second.response_headers())[b"x-seen"] == b"request-bbbb-2"


def test_access_log_records_request_without_query_string(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app, _ = _app_returning(status=201)
    with caplog.at_level(logging.INFO, logger="nexus.http"):
        _run(RequestContextMiddleware(app), _http_scope([(b"x-request-id", VALID_ID.encode())]))
    [record] = [r for r in caplog.records if r.name == "nexus.http"]
    assert record.getMessage() == "http_request"
    assert record.__dict__["http_method"] == "GET"
    assert record.__dict__["http_route"] == UNMATCHED_ROUTE  # no router recorded a route
    assert "http_path" not in record.__dict__
    assert record.__dict__["http_status"] == 201
    assert record.__dict__["duration_ms"] >= 0
    assert "should-not-be-logged" not in str(record.__dict__)
    assert "user-supplied-path-value-42" not in str(record.__dict__)


def test_unhandled_exception_becomes_generic_problem(
    caplog: pytest.LogCaptureFixture,
) -> None:
    leaked_text = "internal detail that must not leak"

    async def failing_app(scope: Scope, receive: Receive, send: Send) -> None:
        raise RuntimeError(leaked_text)

    with caplog.at_level(logging.INFO):
        recorder = _run(
            RequestContextMiddleware(failing_app),
            _http_scope([(b"x-request-id", VALID_ID.encode())]),
        )

    start, body = recorder.messages
    assert start["status"] == 500
    headers = dict(start["headers"])
    assert headers[b"content-type"] == b"application/problem+json"
    assert headers[b"x-request-id"] == VALID_ID.encode()
    assert headers[b"content-length"] == str(len(body["body"])).encode()
    document = json.loads(body["body"])
    assert document == {
        "type": "https://github.com/faiza-ijaz0/Nexus-AI/blob/main/docs/api/problems.md#internal-error",
        "title": "Internal server error",
        "status": 500,
        "detail": "An unexpected error occurred.",
        "code": "internal_error",
        "request_id": VALID_ID,
    }
    assert leaked_text not in body["body"].decode()

    [error] = [r for r in caplog.records if r.name == "nexus.api.errors"]
    assert error.exc_info is not None
    [access] = [r for r in caplog.records if r.name == "nexus.http"]
    assert access.__dict__["http_status"] == 500
    assert current_request_id() is None


def test_exception_after_response_started_is_reraised(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def half_app(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("stream broke")

    with caplog.at_level(logging.INFO), pytest.raises(RuntimeError, match="stream broke"):
        _run(RequestContextMiddleware(half_app), _http_scope())
    [access] = [r for r in caplog.records if r.name == "nexus.http"]
    assert access.__dict__["http_status"] == 200
    assert current_request_id() is None


def test_access_log_uses_route_recorded_by_inner_router(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class _Route:
        path = "/items/{item_id}"

    async def routing_app(scope: Scope, receive: Receive, send: Send) -> None:
        scope["route"] = _Route()  # what a router does on a match
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    with caplog.at_level(logging.INFO, logger="nexus.http"):
        _run(RequestContextMiddleware(routing_app), _http_scope())
    [record] = [r for r in caplog.records if r.name == "nexus.http"]
    assert record.__dict__["http_route"] == "/items/{item_id}"
    assert "user-supplied-path-value-42" not in str(record.__dict__)
