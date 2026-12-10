# Architecture overview

Authoritative sources: [PROJECT_PLAN.md §5–§13](../../PROJECT_PLAN.md#5-architecture) and the
[ADRs](../adr/README.md). This page explains how the architecture is **enforced** in code.

## Module dependency direction

Encoded as the import-linter contract `module-direction` in the root `pyproject.toml`. Higher
layers may import lower layers, never the reverse. Modules on the same row are independent
of each other.

| Layer (high → low) | Modules |
|---|---|
| 1 | `workflows` |
| 2 | `agents` |
| 3 | `evaluation` |
| 4 | `knowledge`, `pipelines`, `analytics`, `ml` |
| 5 | `datasets`, `ai` |
| 6 | `storage`, `jobs`, `observability` |
| 7 | `identity` |
| 8 | `core` |

Changing this order is an architectural decision and needs an ADR.

## Public interfaces and layering

Enforced by `packages/nexus/tests/architecture/test_module_boundaries.py`:

1. Cross-module imports must target `nexus.<module>.application` (the public interface).
   `nexus.core` is shared infrastructure and is exempt.
2. A `domain` layer imports only its own domain and `nexus.core.domain`.

The rule engine is also tested against synthetic import graphs, so CI proves that violations
are detected.

## Not yet enforced (later milestones)

| Rule | Mechanism | Milestone |
|---|---|---|
| Domain layers free of frameworks (FastAPI, SQLAlchemy, ...) | import-linter `forbidden` contract, once those dependencies exist | M1 |
| No cross-module table access | Code review now; per-module schema ownership tests | M1–M2 |
| Tenant isolation | RLS introspection and negative cross-tenant suite | M2 |
| API contract drift | OpenAPI → generated client diff in CI | M3 |
