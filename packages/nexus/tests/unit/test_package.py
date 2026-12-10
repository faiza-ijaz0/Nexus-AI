"""Smoke tests for the ``nexus`` package skeleton (M0)."""

import importlib
from pathlib import Path

import nexus

EXPECTED_MODULES = frozenset(
    {
        "agents",
        "ai",
        "analytics",
        "core",
        "datasets",
        "evaluation",
        "identity",
        "jobs",
        "knowledge",
        "ml",
        "observability",
        "pipelines",
        "storage",
        "workflows",
    }
)


def test_version_is_exposed() -> None:
    assert nexus.__version__ == "0.0.0"


def test_package_is_typed() -> None:
    package_dir = Path(nexus.__file__).parent
    assert (package_dir / "py.typed").is_file()


def test_module_set_matches_project_plan() -> None:
    package_dir = Path(nexus.__file__).parent
    found = {p.name for p in package_dir.iterdir() if (p / "__init__.py").is_file()}
    assert found == EXPECTED_MODULES


def test_every_module_imports_and_documents_its_status() -> None:
    for name in sorted(EXPECTED_MODULES):
        module = importlib.import_module(f"nexus.{name}")
        assert module.__doc__, f"nexus.{name} must have a docstring"
        assert "Status:" in module.__doc__, f"nexus.{name} docstring must state its status"
