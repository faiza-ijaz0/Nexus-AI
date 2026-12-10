"""Architecture rules that import-linter cannot express (ADR-0001, PROJECT_PLAN.md §5.3).

Rules checked against the real import graph of ``nexus``:

1. A module may import another business module only through its public interface,
   ``nexus.<other>.application`` (or submodules of it). ``nexus.core`` is shared
   infrastructure and may be imported by any module.
2. A module's ``domain`` layer may import only its own ``domain`` layer and
   ``nexus.core.domain``.

The rule engine is tested against synthetic graphs, so CI proves that violations are
detected even while the real package has no cross-module imports yet.
"""

from dataclasses import dataclass

import grimp
import pytest

ROOT = "nexus"
SHARED_MODULE = "core"
PUBLIC_LAYER = "application"
DOMAIN_LAYER = "domain"


@dataclass(frozen=True, order=True)
class Violation:
    importer: str
    imported: str
    rule: str


def _parts(module: str) -> list[str]:
    return module.split(".")


def _top_module(module: str) -> str | None:
    parts = _parts(module)
    return parts[1] if len(parts) >= 2 and parts[0] == ROOT else None


def _layer(module: str) -> str | None:
    parts = _parts(module)
    return parts[2] if len(parts) >= 3 and parts[0] == ROOT else None


def find_violations(graph: grimp.ImportGraph) -> list[Violation]:
    violations: list[Violation] = []
    for importer in graph.modules:
        importer_top = _top_module(importer)
        if importer_top is None:
            continue
        for imported in graph.find_modules_directly_imported_by(importer):
            imported_top = _top_module(imported)
            if imported_top is None:
                continue  # external package or the root package itself

            if imported_top not in (importer_top, SHARED_MODULE) and (
                _layer(imported) != PUBLIC_LAYER
            ):
                violations.append(
                    Violation(importer, imported, "cross-module import must target .application")
                )

            if _layer(importer) == DOMAIN_LAYER:
                allowed_prefixes = (
                    f"{ROOT}.{importer_top}.{DOMAIN_LAYER}",
                    f"{ROOT}.{SHARED_MODULE}.{DOMAIN_LAYER}",
                )
                if not any(imported == p or imported.startswith(p + ".") for p in allowed_prefixes):
                    violations.append(
                        Violation(importer, imported, "domain may import only domain layers")
                    )
    return sorted(violations)


def _graph(*imports: tuple[str, str]) -> grimp.ImportGraph:
    graph = grimp.ImportGraph()
    for importer, imported in imports:
        graph.add_module(importer)
        graph.add_module(imported)
        graph.add_import(importer=importer, imported=imported)
    return graph


def test_real_package_has_no_boundary_violations() -> None:
    graph = grimp.build_graph(ROOT)
    assert find_violations(graph) == []


@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("nexus.knowledge.application.search", "nexus.ai.application.ports"),
        ("nexus.datasets.infrastructure.repo", "nexus.core.infrastructure.db"),
        ("nexus.ml.domain.model", "nexus.core.domain.ids"),
        ("nexus.ml.domain.model", "nexus.ml.domain.metrics"),
        ("nexus.ml.api.routes", "nexus.ml.infrastructure.repo"),
    ],
)
def test_allowed_imports_pass(importer: str, imported: str) -> None:
    assert find_violations(_graph((importer, imported))) == []


@pytest.mark.parametrize(
    ("importer", "imported", "rule"),
    [
        (
            "nexus.knowledge.application.search",
            "nexus.ai.infrastructure.ollama",
            "cross-module import must target .application",
        ),
        (
            "nexus.agents.api.routes",
            "nexus.knowledge.domain.chunk",
            "cross-module import must target .application",
        ),
        (
            "nexus.workflows.application.run",
            "nexus.pipelines",
            "cross-module import must target .application",
        ),
        (
            "nexus.ml.domain.model",
            "nexus.ml.infrastructure.repo",
            "domain may import only domain layers",
        ),
        (
            "nexus.ml.domain.model",
            "nexus.core.infrastructure.db",
            "domain may import only domain layers",
        ),
    ],
)
def test_violations_are_detected(importer: str, imported: str, rule: str) -> None:
    assert find_violations(_graph((importer, imported))) == [Violation(importer, imported, rule)]
