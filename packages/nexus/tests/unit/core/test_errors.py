"""Tests for typed domain errors."""

import pytest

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

ALL_ERRORS: list[type[NexusError]] = [
    NotFoundError,
    ConflictError,
    InvalidInputError,
    AuthenticationRequiredError,
    PermissionDeniedError,
    RateLimitedError,
    DependencyUnavailableError,
]


def test_codes_are_unique_and_snake_case() -> None:
    codes = [error.code for error in ALL_ERRORS]
    assert len(set(codes)) == len(codes)
    for code in codes:
        assert code == code.lower()
        assert code.replace("_", "").isalnum()


@pytest.mark.parametrize("error_type", ALL_ERRORS)
def test_every_error_is_a_nexus_error_with_a_default_detail(error_type: type[NexusError]) -> None:
    error = error_type()
    assert isinstance(error, NexusError)
    assert error.detail == error_type.default_detail
    assert str(error) == error.detail


def test_custom_detail_and_extensions_are_kept() -> None:
    error = ConflictError("Version mismatch.", extensions={"expected_version": 3})
    assert error.detail == "Version mismatch."
    assert error.extensions == {"expected_version": 3}


def test_extensions_are_read_only_and_copied() -> None:
    source: dict[str, str | int | float | bool | None] = {"field": "name"}
    error = InvalidInputError(extensions=source)
    source["field"] = "changed"
    assert error.extensions["field"] == "name"
    with pytest.raises(TypeError):
        error.extensions["field"] = "x"  # type: ignore[index]


def test_rate_limited_carries_retry_after() -> None:
    assert RateLimitedError(retry_after_seconds=30).retry_after_seconds == 30
    assert RateLimitedError().retry_after_seconds is None


def test_rate_limited_rejects_negative_retry_after() -> None:
    with pytest.raises(ValueError, match="retry_after_seconds"):
        RateLimitedError(retry_after_seconds=-1)


def test_repr_shows_code_and_detail() -> None:
    assert repr(NotFoundError()) == (
        "NotFoundError(code='not_found', detail='The requested resource was not found.')"
    )


def test_domain_errors_module_is_framework_free() -> None:
    import nexus.core.domain.errors as module

    source = module.__loader__.get_source(module.__name__)  # type: ignore[union-attr]
    assert source is not None
    for framework in ("fastapi", "starlette", "sqlalchemy", "psycopg", "pydantic", "structlog"):
        assert f"import {framework}" not in source
        assert f"from {framework}" not in source
