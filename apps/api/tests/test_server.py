"""Tests for the server entry point. No socket is opened and no server is started."""

import asyncio
import os
import runpy
import sys
from pathlib import Path

import pytest
import uvicorn

from nexus.core.infrastructure.settings import Settings
from nexus.observability.infrastructure.logging import reset_logging
from nexus_api import server


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in list(os.environ):
        if name.upper().startswith(("NEXUS_", "PG")):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # no developer .env is read


def test_windows_uses_selector_event_loop() -> None:
    assert server.event_loop_factory("win32") is asyncio.SelectorEventLoop


def test_other_platforms_use_default_event_loop() -> None:
    assert server.event_loop_factory("linux") is asyncio.new_event_loop


def test_current_platform_loop_is_supported_by_psycopg() -> None:
    loop = server.event_loop_factory()()
    try:
        if sys.platform == "win32":
            assert isinstance(loop, asyncio.SelectorEventLoop)
    finally:
        loop.close()


def test_build_config_is_hardened() -> None:
    settings = Settings(_env_file=None, api_port=8123)
    config = server.build_config(settings)
    assert (config.host, config.port) == ("127.0.0.1", 8123)
    assert config.log_config is None
    assert config.access_log is False
    assert config.server_header is False
    assert config.proxy_headers is False
    assert config.reload is False
    assert config.lifespan == "on"


def test_main_serves_with_settings_and_selector_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, object] = {}

    async def fake_serve(self: uvicorn.Server, sockets: object = None) -> None:
        calls["host"] = self.config.host
        calls["port"] = self.config.port
        calls["loop"] = type(asyncio.get_running_loop())

    monkeypatch.setattr(uvicorn.Server, "serve", fake_serve)
    monkeypatch.setenv("NEXUS_API_PORT", "8124")
    try:
        assert server.main() == 0
    finally:
        reset_logging()
    assert (calls["host"], calls["port"]) == ("127.0.0.1", 8124)
    if sys.platform == "win32":
        assert calls["loop"] is asyncio.SelectorEventLoop


@pytest.mark.parametrize(
    ("variable", "value"),
    [("NEXUS_API_PORT", "5433"), ("NEXUS_API_HOST", "0.0.0.0")],  # noqa: S104
)
def test_main_refuses_unsafe_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], variable: str, value: str
) -> None:
    monkeypatch.setattr(uvicorn.Server, "serve", _must_not_serve)
    monkeypatch.setenv(variable, value)
    assert server.main() == 2
    assert "invalid configuration" in capsys.readouterr().err


def test_invalid_configuration_message_hides_secret_values(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = "-".join(("fake", "server", "value", "c0de"))
    monkeypatch.setattr(uvicorn.Server, "serve", _must_not_serve)
    monkeypatch.setenv("NEXUS_DB_APP_PASSWORD", fake)
    monkeypatch.setenv("NEXUS_DB_PORT", "5433")
    assert server.main() == 2
    assert fake not in capsys.readouterr().err


def test_python_dash_m_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "main", lambda: 7)
    sys.modules.pop("nexus_api.__main__", None)
    with pytest.raises(SystemExit) as exited:
        runpy.run_module("nexus_api", run_name="__main__")
    assert exited.value.code == 7


async def _must_not_serve(self: uvicorn.Server, sockets: object = None) -> None:
    raise AssertionError("server must not start with invalid configuration")
