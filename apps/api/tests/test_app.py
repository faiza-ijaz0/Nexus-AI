"""Tests for the API application factory and the liveness endpoint."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from nexus.core.api.request_context import RequestContextMiddleware
from nexus.core.infrastructure.settings import Settings
from nexus_api.app import create_app


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.upper().startswith(("NEXUS_", "PG")):
            monkeypatch.delenv(name, raising=False)


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(_settings())) as test_client:
        yield test_client


def test_live_endpoint(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


def test_live_endpoint_preserves_client_request_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "client-live-0001"})
    assert response.headers["x-request-id"] == "client-live-0001"


def test_unknown_route_is_a_problem_response(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_settings_are_attached_to_app_state() -> None:
    settings = _settings()
    assert create_app(settings).state.settings is settings


def test_request_context_middleware_is_outermost_user_middleware() -> None:
    app = create_app(_settings())
    outermost: object = app.user_middleware[0].cls
    assert outermost is RequestContextMiddleware


def test_no_server_or_framework_identification_headers(client: TestClient) -> None:
    response = client.get("/health/live")
    assert "server" not in response.headers
    assert "x-powered-by" not in response.headers


@pytest.mark.parametrize("env", ["development", "test"])
def test_docs_are_available_outside_production(env: str) -> None:
    with TestClient(create_app(_settings(env=env))) as test_client:
        assert test_client.get("/openapi.json").status_code == 200
        assert test_client.get("/docs").status_code == 200


def test_docs_are_disabled_in_production() -> None:
    with TestClient(create_app(_settings(env="production"))) as test_client:
        assert test_client.get("/openapi.json").status_code == 404
        assert test_client.get("/docs").status_code == 404
        assert test_client.get("/redoc").status_code == 404
        assert test_client.get("/health/live").status_code == 200


def test_openapi_describes_live_endpoint(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "NEXUS AI API"
    assert "/health/live" in schema["paths"]
