"""Tests for RFC 9457 problem documents and the FastAPI problem handlers."""

import re
from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from nexus.core.api import problem_details
from nexus.core.api.problem_details import (
    INTERNAL_ERROR,
    PROBLEM_CATALOG,
    PROBLEM_TYPE_BASE,
    http_problem_type,
    problem_document,
)
from nexus.core.api.problems import install_problem_handlers, problem_type_for
from nexus.core.api.request_context import RequestContextMiddleware
from nexus.core.application.context import request_scope
from nexus.core.domain.errors import (
    AuthenticationRequiredError,
    ConflictError,
    DependencyUnavailableError,
    InvalidInputError,
    NexusError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
)

PROBLEM_JSON = "application/problem+json"
REQUEST_ID = "problem-test-0001"

# --------------------------------------------------------------------------- documents


def test_every_domain_error_has_a_documented_problem_type() -> None:
    for error_class in (
        NotFoundError,
        ConflictError,
        InvalidInputError,
        AuthenticationRequiredError,
        PermissionDeniedError,
        RateLimitedError,
        DependencyUnavailableError,
    ):
        assert error_class.code in PROBLEM_CATALOG


def test_unknown_error_code_maps_to_internal_error() -> None:
    assert problem_type_for(NexusError()) is INTERNAL_ERROR


def test_type_uri_points_at_documentation_anchor() -> None:
    assert PROBLEM_CATALOG["rate_limited"].uri == PROBLEM_TYPE_BASE + "rate-limited"


def test_problem_document_members_and_request_id() -> None:
    with request_scope(REQUEST_ID):
        document = problem_document(
            PROBLEM_CATALOG["conflict"], detail="Version mismatch.", instance="/x/1"
        )
    assert document == {
        "type": PROBLEM_TYPE_BASE + "conflict",
        "title": "Conflict",
        "status": 409,
        "detail": "Version mismatch.",
        "instance": "/x/1",
        "code": "conflict",
        "request_id": REQUEST_ID,
    }


def test_problem_document_omits_empty_optional_members() -> None:
    document = problem_document(PROBLEM_CATALOG["conflict"])
    assert set(document) == {"type", "title", "status", "code"}


def test_extensions_cannot_override_standard_members() -> None:
    document = problem_document(
        PROBLEM_CATALOG["conflict"],
        extensions={"status": 200, "type": "x", "code": "ok", "request_id": "r", "field": "v"},
    )
    assert (document["status"], document["code"], document["field"]) == (409, "conflict", "v")
    assert "request_id" not in document


@pytest.mark.parametrize(
    ("status", "code", "uri_is_documented"),
    [
        (404, "not_found", True),
        (401, "authentication_required", True),
        (503, "dependency_unavailable", True),
        (405, "method_not_allowed", False),
        (400, "bad_request", False),
        (422, "unprocessable_content", False),
        (599, "http_error", False),
    ],
)
def test_http_problem_types(status: int, code: str, uri_is_documented: bool) -> None:
    problem = http_problem_type(status)
    assert (problem.status, problem.code) == (status, code)
    document = problem_document(problem)
    assert (document["type"] != "about:blank") is uri_is_documented


# --------------------------------------------------------------------------- handlers


def _app() -> FastAPI:
    app = FastAPI()
    install_problem_handlers(app)

    errors: dict[str, NexusError] = {
        "not-found": NotFoundError(),
        "conflict": ConflictError("Version 3 is stale.", extensions={"current_version": 4}),
        "invalid": InvalidInputError("Name is taken."),
        "unauthenticated": AuthenticationRequiredError(),
        "forbidden": PermissionDeniedError(),
        "rate-limited": RateLimitedError(retry_after_seconds=30),
        "rate-limited-no-hint": RateLimitedError(),
        "unavailable": DependencyUnavailableError(),
        "base": NexusError("internal wording that must not leak"),
    }

    @app.get("/errors/{name}")
    async def raise_error(name: str) -> None:
        raise errors[name]

    @app.get("/items/{item_id}")
    async def get_item(item_id: int, limit: int = 10) -> dict[str, int]:
        return {"item_id": item_id, "limit": limit}

    @app.get("/http/{status}")
    async def raise_http(status: int) -> None:
        raise HTTPException(status_code=status, detail="custom framework detail")

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("unexpected crash wording")

    app.add_middleware(RequestContextMiddleware)
    return app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(_app(), headers={"X-Request-ID": REQUEST_ID}) as test_client:
        yield test_client


def _problem(response: Any, status: int) -> dict[str, Any]:
    assert response.status_code == status
    assert response.headers["content-type"] == PROBLEM_JSON
    assert response.headers["x-request-id"] == REQUEST_ID
    document: dict[str, Any] = response.json()
    assert document["status"] == status
    assert document["request_id"] == REQUEST_ID
    return document


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("not-found", 404, "not_found"),
        ("conflict", 409, "conflict"),
        ("invalid", 422, "invalid_input"),
        ("unauthenticated", 401, "authentication_required"),
        ("forbidden", 403, "permission_denied"),
        ("rate-limited", 429, "rate_limited"),
        ("unavailable", 503, "dependency_unavailable"),
        ("base", 500, "internal_error"),
    ],
)
def test_domain_errors_map_to_problems(
    client: TestClient, name: str, status: int, code: str
) -> None:
    document = _problem(client.get(f"/errors/{name}"), status)
    assert document["code"] == code
    assert document["type"] == PROBLEM_TYPE_BASE + code.replace("_", "-")
    assert document["instance"] == "/errors/{name}"  # route template, not the raw path


def test_domain_detail_and_extensions_are_returned(client: TestClient) -> None:
    document = _problem(client.get("/errors/conflict"), 409)
    assert document["detail"] == "Version 3 is stale."
    assert document["current_version"] == 4


def test_retry_after_header(client: TestClient) -> None:
    assert client.get("/errors/rate-limited").headers["retry-after"] == "30"
    assert "retry-after" not in client.get("/errors/rate-limited-no-hint").headers


def test_base_error_hides_its_detail(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    response = client.get("/errors/base")
    document = _problem(response, 500)
    assert document["detail"] == "An unexpected error occurred."
    assert "internal wording" not in response.text
    assert any(r.name == "nexus.api.errors" for r in caplog.records)


def test_unhandled_exception_is_generic_500(client: TestClient) -> None:
    response = client.get("/crash")
    document = _problem(response, 500)
    assert document["code"] == "internal_error"
    assert document["instance"] == "/crash"
    assert "unexpected crash wording" not in response.text


def test_validation_errors_do_not_echo_input(client: TestClient) -> None:
    submitted = "not-a-number-SENSITIVE-INPUT"
    response = client.get(f"/items/{submitted}", params={"limit": "also-SENSITIVE"})
    document = _problem(response, 422)
    assert document["code"] == "validation_failed"
    assert document["type"] == PROBLEM_TYPE_BASE + "validation-failed"
    assert "SENSITIVE" not in response.text
    locations = [tuple(error["loc"]) for error in document["errors"]]
    assert ("path", "item_id") in locations
    assert ("query", "limit") in locations
    for error in document["errors"]:
        assert set(error) == {"loc", "msg", "type"}


def test_unknown_route_looks_like_missing_resource(client: TestClient) -> None:
    route_missing = _problem(client.get("/no/such/route"), 404)
    assert "instance" not in route_missing
    resource_missing = _problem(client.get("/errors/not-found"), 404)
    for member in ("type", "title", "status", "detail", "code"):
        assert route_missing[member] == resource_missing[member]


def test_method_not_allowed_keeps_allow_header(client: TestClient) -> None:
    response = client.post("/items/1")
    document = _problem(response, 405)
    assert document["type"] == "about:blank"
    assert document["title"] == "Method Not Allowed"
    assert document["code"] == "method_not_allowed"
    assert response.headers["allow"] == "GET"


def test_custom_http_exception_detail_is_kept_for_undocumented_statuses(
    client: TestClient,
) -> None:
    document = _problem(client.get("/http/418"), 418)
    assert document["detail"] == "custom framework detail"
    assert document["type"] == "about:blank"


def test_documented_http_exception_uses_domain_wording(client: TestClient) -> None:
    response = client.get("/http/404")
    document = _problem(response, 404)
    assert document["detail"] == NotFoundError.default_detail
    assert "custom framework detail" not in response.text


def test_every_problem_type_is_documented() -> None:
    docs = Path(__file__).resolve().parents[5] / "docs" / "api" / "problems.md"
    headings = set(re.findall(r"^### ([a-z-]+)$", docs.read_text(encoding="utf-8"), re.MULTILINE))
    anchors = {problem.uri.removeprefix(PROBLEM_TYPE_BASE) for problem in PROBLEM_CATALOG.values()}
    assert anchors == headings


# --------------------------------------------------------------------------- version stability
# Python 3.13 renamed four statuses to their RFC 9110 names (3.12 still reports the legacy
# names). Problem codes are a public API contract, so they must not depend on the interpreter.

RENAMED_IN_PY313 = {
    # status: (stable RFC 9110 code, title, legacy Python 3.12 name, legacy 3.12 phrase)
    413: (
        "content_too_large",
        "Content Too Large",
        "REQUEST_ENTITY_TOO_LARGE",
        "Request Entity Too Large",
    ),
    414: ("uri_too_long", "URI Too Long", "REQUEST_URI_TOO_LONG", "Request-URI Too Long"),
    416: (
        "range_not_satisfiable",
        "Range Not Satisfiable",
        "REQUESTED_RANGE_NOT_SATISFIABLE",
        "Requested Range Not Satisfiable",
    ),
    422: (
        "unprocessable_content",
        "Unprocessable Content",
        "UNPROCESSABLE_ENTITY",
        "Unprocessable Entity",
    ),
}


class _LegacyPython312Status:
    """Stand-in for ``http.HTTPStatus`` that reports Python 3.12's legacy names and phrases."""

    def __init__(self, value: int) -> None:
        real = HTTPStatus(value)
        legacy = RENAMED_IN_PY313.get(value)
        self.value = value
        self.name = legacy[2] if legacy else real.name
        self.phrase = legacy[3] if legacy else real.phrase


def _error_statuses() -> list[int]:
    return [status.value for status in HTTPStatus if 400 <= status.value < 600]


@pytest.mark.parametrize("status", sorted(RENAMED_IN_PY313))
def test_renamed_statuses_use_stable_rfc9110_names(status: int) -> None:
    code, title, legacy_name, legacy_phrase = RENAMED_IN_PY313[status]
    problem = http_problem_type(status)
    assert (problem.code, problem.title, problem.status) == (code, title, status)
    assert problem.code != legacy_name.lower()
    assert problem.title != legacy_phrase


@pytest.mark.parametrize("status", sorted(RENAMED_IN_PY313))
def test_renamed_statuses_are_identical_under_python312_names(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    expected = http_problem_type(status)
    monkeypatch.setattr(problem_details, "HTTPStatus", _LegacyPython312Status)
    assert http_problem_type(status) == expected


def test_no_error_status_depends_on_the_interpreters_http_status_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = {status: http_problem_type(status) for status in _error_statuses()}

    def forbidden(value: int) -> HTTPStatus:
        raise AssertionError(f"http.HTTPStatus consulted for error status {value}")

    monkeypatch.setattr(problem_details, "HTTPStatus", forbidden)
    assert {status: http_problem_type(status) for status in _error_statuses()} == expected


def test_unrenamed_error_statuses_keep_their_standard_names() -> None:
    # Unrelated behaviour is unchanged: statuses Python never renamed keep the stdlib values.
    for status in _error_statuses():
        if status in RENAMED_IN_PY313 or http_problem_type(status).code in PROBLEM_CATALOG:
            continue
        problem = http_problem_type(status)
        assert (problem.code, problem.title) == (
            HTTPStatus(status).name.lower(),
            HTTPStatus(status).phrase,
        )


def test_non_error_statuses_still_use_standard_names() -> None:
    assert (http_problem_type(302).code, http_problem_type(302).title) == ("found", "Found")


@pytest.mark.parametrize("status", sorted(RENAMED_IN_PY313))
def test_renamed_statuses_in_http_responses(client: TestClient, status: int) -> None:
    code, title, legacy_name, _ = RENAMED_IN_PY313[status]
    response = client.get(f"/http/{status}")
    document = _problem(response, status)
    assert (document["code"], document["title"], document["type"]) == (code, title, "about:blank")
    assert legacy_name.lower() not in response.text
