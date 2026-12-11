"""End-to-end access-log privacy: real FastAPI routing through the JSON logging pipeline.

User-supplied path segments, identifiers and query values must never appear in the access
log; only the matched route template (or the fixed value ``unmatched``) is recorded.
"""

import io
import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nexus.core.api.problems import install_problem_handlers
from nexus.core.api.request_context import UNMATCHED_ROUTE, RequestContextMiddleware
from nexus.observability.infrastructure.logging import configure_logging, reset_logging

# Distinctive values standing in for user data (IDs, e-mail-like slugs, reset tokens).
TENANT_ID = "0193b0d2-5c1e-7a4b-9f00-userorg00001"
ITEM_ID = "4242424242"
EMAIL_SLUG = "jane.doe-at-example.test"
RESET_TOKEN = "".join(("resetTOKEN", "notReal", "a1b2c3d4"))
QUERY_VALUE = "query-value-SENSITIVE"
USER_VALUES = (TENANT_ID, ITEM_ID, EMAIL_SLUG, RESET_TOKEN, QUERY_VALUE)


def _app() -> FastAPI:
    app = FastAPI()
    install_problem_handlers(app)

    @app.get("/orgs/{org_id}/items/{item_id}")
    async def get_item(org_id: str, item_id: int) -> dict[str, str]:
        return {"ok": "yes"}

    @app.get("/users/{slug}")
    async def get_user(slug: str) -> dict[str, str]:
        return {"ok": "yes"}

    @app.post("/password-resets/{token}")
    async def reset(token: str) -> None:
        raise RuntimeError(f"reset failed for {token}")

    app.add_middleware(RequestContextMiddleware)
    return app


@pytest.fixture
def log_stream() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(level="INFO", log_format="json", stream=stream)
    yield stream
    reset_logging()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(_app()) as test_client:
        yield test_client


def _access_lines(stream: io.StringIO) -> list[dict[str, Any]]:
    lines = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    return [line for line in lines if line.get("logger") == "nexus.http"]


def _assert_no_user_values(stream: io.StringIO) -> None:
    access = json.dumps(_access_lines(stream))
    for value in USER_VALUES:
        assert value not in access


def test_matched_route_logs_template_only(client: TestClient, log_stream: io.StringIO) -> None:
    response = client.get(f"/orgs/{TENANT_ID}/items/{ITEM_ID}", params={"q": QUERY_VALUE})
    assert response.status_code == 200
    [line] = _access_lines(log_stream)
    assert line["http_route"] == "/orgs/{org_id}/items/{item_id}"
    assert (line["http_method"], line["http_status"]) == ("GET", 200)
    assert line["request_id"] == response.headers["x-request-id"]
    assert "http_path" not in line
    _assert_no_user_values(log_stream)


def test_validation_failure_logs_template_only(client: TestClient, log_stream: io.StringIO) -> None:
    response = client.get(f"/orgs/{TENANT_ID}/items/{EMAIL_SLUG}")
    assert response.status_code == 422
    [line] = _access_lines(log_stream)
    assert line["http_route"] == "/orgs/{org_id}/items/{item_id}"
    _assert_no_user_values(log_stream)


def test_unmatched_path_logs_fixed_fallback(client: TestClient, log_stream: io.StringIO) -> None:
    response = client.get(f"/no-such-area/{EMAIL_SLUG}/{RESET_TOKEN}", params={"t": QUERY_VALUE})
    assert response.status_code == 404
    [line] = _access_lines(log_stream)
    assert line["http_route"] == UNMATCHED_ROUTE
    assert (line["http_status"], line["http_method"]) == (404, "GET")
    _assert_no_user_values(log_stream)


def test_unhandled_error_logs_template_only(client: TestClient, log_stream: io.StringIO) -> None:
    response = client.post(f"/password-resets/{RESET_TOKEN}")
    assert response.status_code == 500
    assert RESET_TOKEN not in response.text
    [line] = _access_lines(log_stream)
    assert line["http_route"] == "/password-resets/{token}"
    assert line["http_status"] == 500
    _assert_no_user_values(log_stream)


def test_user_route_logs_template_only(client: TestClient, log_stream: io.StringIO) -> None:
    assert client.get(f"/users/{EMAIL_SLUG}").status_code == 200
    [line] = _access_lines(log_stream)
    assert line["http_route"] == "/users/{slug}"
    _assert_no_user_values(log_stream)
