# `nexus` Python package

The NEXUS AI backend as a modular monolith ([ADR-0001](../../docs/adr/0001-modular-monolith.md)).
One package, deployed as two process types (API and worker) from milestone M1 onward.

**Status (M0):** structure only. Each module contains a docstring describing its responsibility;
no features are implemented. See the feature status matrix in
[`PROJECT_PLAN.md` §4](../../PROJECT_PLAN.md#4-feature-status-model-honesty-policy).

## Modules

| Module | Responsibility |
|---|---|
| `core` | Config, DB sessions, tenant context, errors, IDs, security primitives |
| `identity` | Users, organizations, memberships, RBAC, sessions, API keys, audit |
| `storage` | Blob storage abstraction |
| `jobs` | PostgreSQL-backed durable job queue and worker runtime |
| `observability` | Logging, tracing and metrics infrastructure |
| `datasets` | Dataset ingestion, profiling, versioning, lineage |
| `ai` | LLM/embedding provider abstraction, structured outputs, prompt registry |
| `pipelines` | Allow-listed transform pipelines |
| `analytics` | Descriptive analytics over dataset versions |
| `ml` | Training, model registry, predictions, forecasting |
| `knowledge` | Document ingestion and hybrid retrieval (RAG) |
| `evaluation` | Golden datasets, eval runs, regression gates |
| `agents` | Controlled agent orchestration with policies and approvals |
| `workflows` | Triggers and multi-step workflow automation |

## Layering inside a module

```
nexus/<module>/
  domain/          # pure entities and rules: no I/O, no frameworks
  application/     # use cases and ports: the module's public interface
  infrastructure/  # repositories, adapters, job handlers
  api/             # FastAPI routers and request/response schemas
```

Layer subpackages are created by the milestone that first adds code to a module.

## Boundary enforcement

- `import-linter` contract `module-direction` (root `pyproject.toml`) enforces the module
  dependency direction.
- `tests/architecture/test_module_boundaries.py` enforces that modules import each other
  only through `nexus.<module>.application`, and that `domain` layers import only their own
  domain and `nexus.core.domain`.
