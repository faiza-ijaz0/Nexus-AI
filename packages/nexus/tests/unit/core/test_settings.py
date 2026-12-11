"""Tests for settings loading, secret handling and ADR-0013 isolation guards."""

import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from nexus.core.infrastructure.settings import (
    RESERVED_PORTS,
    Settings,
    is_loopback_host,
    load_settings,
)

# A clearly fake value used only to prove it never leaks. Built at runtime so secret scanners
# do not mistake a literal for a credential. Not a real credential.
FAKE_PASSWORD = "-".join(("test", "only", "not", "real", "7f3a"))


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove NEXUS_* and PG* variables so tests never see the developer's configuration."""
    for name in list(os.environ):
        if name.upper().startswith(("NEXUS_", "PG")):
            monkeypatch.delenv(name, raising=False)


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)


# --------------------------------------------------------------------------- defaults


def test_defaults_are_safe_local_values() -> None:
    settings = load_settings(env_file=None)
    assert settings.env == "development"
    assert (settings.api_host, settings.api_port) == ("127.0.0.1", 8000)
    assert (settings.db_host, settings.db_port) == ("127.0.0.1", 5432)
    assert (settings.db_name, settings.db_app_user) == ("nexus_dev", "nexus_app")
    assert settings.db_app_password is None
    assert settings.database_password() is None
    assert (settings.log_level, settings.log_format) == ("INFO", "json")


def test_settings_are_immutable() -> None:
    settings = _settings()
    with pytest.raises(ValidationError):
        settings.db_port = 5432  # type: ignore[misc]


# --------------------------------------------------------------------------- sources


def test_environment_variables_are_read_with_nexus_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("NEXUS_DB_NAME", "nexus_other")
    monkeypatch.setenv("NEXUS_API_PORT", "8100")
    monkeypatch.setenv("NEXUS_LOG_LEVEL", "debug")
    settings = load_settings(env_file=None)
    assert settings.db_name == "nexus_other"
    assert settings.api_port == 8100
    assert settings.log_level == "DEBUG"


def test_env_file_is_read_and_environment_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "NEXUS_DB_NAME=nexus_from_file\nNEXUS_API_PORT=8200\nNEXUS_AI_PROVIDER=fake\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("NEXUS_API_PORT", "8300")
    settings = load_settings(env_file=env_file)
    assert settings.db_name == "nexus_from_file"
    assert settings.api_port == 8300  # environment overrides the file


def test_missing_env_file_is_ignored(tmp_path: Path) -> None:
    assert load_settings(env_file=tmp_path / "absent.env").db_name == "nexus_dev"


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("PGHOST", "203.0.113.10"),
        ("PGPORT", "5433"),
        ("PGDATABASE", "postgres"),
        ("PGUSER", "postgres"),
        ("PGPASSWORD", FAKE_PASSWORD),
        ("DATABASE_URL", "postgresql://203.0.113.10:5433/x"),
    ],
)
def test_ambient_postgres_variables_are_never_used(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    settings = load_settings(env_file=None)
    assert settings.database_target == "nexus_dev on 127.0.0.1:5432"
    assert settings.database_password() is None


# --------------------------------------------------------------------------- port 5433


def test_reserved_ports_contain_5433() -> None:
    assert 5433 in RESERVED_PORTS


@pytest.mark.parametrize("env", ["development", "test", "production"])
@pytest.mark.parametrize("field", ["db_port", "api_port"])
def test_port_5433_is_refused_in_every_environment(env: str, field: str) -> None:
    with pytest.raises(ValidationError, match="ADR-0013"):
        _settings(env=env, **{field: 5433})


def test_port_5433_from_environment_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_DB_PORT", "5433")
    with pytest.raises(ValidationError, match="reserved"):
        load_settings(env_file=None)


@pytest.mark.parametrize("port", [0, 65536, -1])
def test_out_of_range_ports_are_refused(port: int) -> None:
    with pytest.raises(ValidationError):
        _settings(db_port=port)


# --------------------------------------------------------------------------- loopback


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "127.10.0.1", "::1", "[::1]"])
def test_loopback_hosts_are_recognised(host: str) -> None:
    assert is_loopback_host(host)


@pytest.mark.parametrize(
    "host",
    ["0.0.0.0", "10.0.0.5", "db.example.com", "", "::"],  # noqa: S104 - verifying rejection
)
def test_non_loopback_hosts_are_recognised(host: str) -> None:
    assert not is_loopback_host(host)


@pytest.mark.parametrize("env", ["development", "test"])
@pytest.mark.parametrize("field", ["db_host", "api_host"])
def test_non_loopback_hosts_are_refused_locally(env: str, field: str) -> None:
    with pytest.raises(ValidationError, match="loopback"):
        _settings(env=env, **{field: "0.0.0.0"})  # noqa: S104 - verifying it is refused


def test_production_allows_non_loopback_hosts() -> None:
    settings = _settings(env="production", db_host="db.example.com", api_host="0.0.0.0")  # noqa: S104
    assert settings.db_host == "db.example.com"


# --------------------------------------------------------------------------- names


@pytest.mark.parametrize("env", ["development", "test"])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("db_name", "postgres"),
        ("db_name", "pulsedesk"),
        ("db_name", "Nexus_dev"),
        ("db_name", "nexus_"),
        ("db_name", "nexus_dev;drop"),
        ("db_app_user", "postgres"),
        ("db_app_user", "nexus-app"),
    ],
)
def test_non_nexus_identifiers_are_refused_locally(env: str, field: str, value: str) -> None:
    with pytest.raises(ValidationError, match="nexus_"):
        _settings(env=env, **{field: value})


def test_identifier_length_respects_postgres_limit() -> None:
    _settings(db_name="nexus_" + "a" * 57)
    with pytest.raises(ValidationError):
        _settings(db_name="nexus_" + "a" * 58)


def test_production_does_not_enforce_prefix() -> None:
    assert _settings(env="production", db_name="appdb").db_name == "appdb"


def test_unknown_environment_is_refused() -> None:
    with pytest.raises(ValidationError):
        _settings(env="staging")


# --------------------------------------------------------------------------- secrets


def test_password_is_masked_everywhere() -> None:
    settings = _settings(db_app_password=FAKE_PASSWORD)
    for rendering in (
        repr(settings),
        str(settings),
        settings.model_dump_json(),
        str(settings.model_dump()),
        settings.database_target,
    ):
        assert FAKE_PASSWORD not in rendering
    password = settings.database_password()
    assert isinstance(password, SecretStr)
    assert password.get_secret_value() == FAKE_PASSWORD


def test_validation_errors_never_echo_input_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_DB_APP_PASSWORD", FAKE_PASSWORD)
    monkeypatch.setenv("NEXUS_DB_HOST", "203.0.113.10")  # triggers a validation error
    with pytest.raises(ValidationError) as caught:
        load_settings(env_file=None)
    assert FAKE_PASSWORD not in str(caught.value)
    assert FAKE_PASSWORD not in repr(caught.value)


def test_field_errors_do_not_echo_rejected_value() -> None:
    with pytest.raises(ValidationError) as caught:
        _settings(api_port=FAKE_PASSWORD)
    assert FAKE_PASSWORD not in str(caught.value)


def test_empty_password_is_treated_as_unset() -> None:
    assert _settings(db_app_password="").db_app_password is None
    assert _settings(db_app_password=SecretStr("")).db_app_password is None


def test_password_file_is_read_and_trimmed(tmp_path: Path) -> None:
    secret_file = tmp_path / "db_password"
    secret_file.write_text(f"{FAKE_PASSWORD}\n", encoding="utf-8")
    settings = _settings(db_app_password_file=secret_file)
    password = settings.database_password()
    assert password is not None
    assert password.get_secret_value() == FAKE_PASSWORD
    assert FAKE_PASSWORD not in repr(settings)


def test_empty_password_file_yields_no_password(tmp_path: Path) -> None:
    secret_file = tmp_path / "db_password"
    secret_file.write_text("\n", encoding="utf-8")
    assert _settings(db_app_password_file=secret_file).database_password() is None


def test_missing_password_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="readable file"):
        _settings(db_app_password_file=tmp_path / "absent")


def test_password_and_password_file_are_mutually_exclusive(tmp_path: Path) -> None:
    secret_file = tmp_path / "db_password"
    secret_file.write_text(FAKE_PASSWORD, encoding="utf-8")
    with pytest.raises(ValidationError, match="not both") as caught:
        _settings(db_app_password=FAKE_PASSWORD, db_app_password_file=secret_file)
    assert FAKE_PASSWORD not in str(caught.value)


def test_database_target_is_log_safe() -> None:
    settings = _settings(db_app_password=FAKE_PASSWORD)
    assert settings.database_target == "nexus_dev on 127.0.0.1:5432"
    assert "nexus_app" not in settings.database_target
