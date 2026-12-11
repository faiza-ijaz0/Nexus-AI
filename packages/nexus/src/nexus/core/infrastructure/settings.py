"""Typed application settings (PROJECT_PLAN.md §5.5) with local-isolation guards (ADR-0013).

Settings come from ``NEXUS_*`` environment variables and, optionally, a git-ignored ``.env``
file. Ambient ``PG*`` variables and connection-string variables are never read: the database
target is always configured explicitly as host, port and name.

Guards:
    * Port 5433 is reserved for another application on the development machine and is refused
      for every port setting, in every environment (ADR-0013).
    * In ``development`` and ``test``: database and API hosts must be loopback addresses, and
      database/role names must carry the ``nexus_`` prefix.
    * Secrets are held as :class:`pydantic.SecretStr`; validation errors never echo input
      values, and ``repr``/``str``/serialization mask them.
"""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["RESERVED_PORTS", "Settings", "is_loopback_host", "load_settings"]

RESERVED_PORTS: frozenset[int] = frozenset({5433})
LOCAL_ENVIRONMENTS: frozenset[str] = frozenset({"development", "test"})
# PostgreSQL identifiers are limited to 63 bytes.
_NEXUS_IDENTIFIER = re.compile(r"^nexus_[a-z0-9_]{1,57}$")

type Environment = Literal["development", "test", "production"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
type LogFormat = Literal["json", "console"]


def is_loopback_host(host: str) -> bool:
    """Return True for ``localhost`` and loopback IP literals (IPv4 or IPv6)."""
    candidate = host.strip().lower().removeprefix("[").removesuffix("]")
    if candidate == "localhost":
        return True
    try:
        return ipaddress.ip_address(candidate).is_loopback
    except ValueError:
        return False


class Settings(BaseSettings):
    """Process-wide configuration. Immutable once loaded."""

    model_config = SettingsConfigDict(
        env_prefix="NEXUS_",
        case_sensitive=False,
        # The shared .env file also holds variables for later milestones.
        extra="ignore",
        frozen=True,
        # Never echo submitted values (which may be secrets) in validation errors.
        hide_input_in_errors=True,
        validate_default=True,
    )

    env: Environment = "development"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    log_level: LogLevel = "INFO"
    log_format: LogFormat = "json"

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "nexus_dev"
    db_app_user: str = "nexus_app"
    db_app_password: SecretStr | None = None
    db_app_password_file: Path | None = None

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("db_app_password", mode="before")
    @classmethod
    def _empty_password_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and value == "":
            return None
        if isinstance(value, SecretStr) and value.get_secret_value() == "":
            return None
        return value

    @field_validator("api_port", "db_port")
    @classmethod
    def _refuse_reserved_ports(cls, value: int) -> int:
        if value in RESERVED_PORTS:
            raise ValueError(
                f"port {value} is reserved for another application on this machine "
                "and is refused (ADR-0013)"
            )
        return value

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        if self.db_app_password is not None and self.db_app_password_file is not None:
            raise ValueError("set NEXUS_DB_APP_PASSWORD or NEXUS_DB_APP_PASSWORD_FILE, not both")
        if self.db_app_password_file is not None and not self.db_app_password_file.is_file():
            raise ValueError("NEXUS_DB_APP_PASSWORD_FILE does not point to a readable file")
        if self.env in LOCAL_ENVIRONMENTS:
            self._check_local_isolation()
        return self

    def _check_local_isolation(self) -> None:
        for name, host in (("NEXUS_DB_HOST", self.db_host), ("NEXUS_API_HOST", self.api_host)):
            if not is_loopback_host(host):
                raise ValueError(f"{name} must be a loopback address in {self.env} (ADR-0013)")
        for name, identifier in (
            ("NEXUS_DB_NAME", self.db_name),
            ("NEXUS_DB_APP_USER", self.db_app_user),
        ):
            if not _NEXUS_IDENTIFIER.fullmatch(identifier):
                raise ValueError(
                    f"{name} must match 'nexus_<lowercase letters, digits, _>' "
                    f"in {self.env} (ADR-0013)"
                )

    def database_password(self) -> SecretStr | None:
        """Return the application role's password from the variable or the password file."""
        if self.db_app_password is not None:
            return self.db_app_password
        if self.db_app_password_file is None:
            return None
        secret = self.db_app_password_file.read_text(encoding="utf-8").strip()
        return SecretStr(secret) if secret else None

    @property
    def database_target(self) -> str:
        """A log-safe description of the database target (no user name or password)."""
        return f"{self.db_name} on {self.db_host}:{self.db_port}"


def load_settings(env_file: Path | None = Path(".env")) -> Settings:
    """Load settings from the environment and, if it exists, ``env_file``.

    Environment variables take precedence over the file. Pass ``env_file=None`` to ignore
    any ``.env`` file (tests do this to stay isolated from the developer's machine).
    """
    return Settings(_env_file=env_file)
