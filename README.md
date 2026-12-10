# NEXUS AI

**Intelligent Data & AI Operations Platform**: a multi-tenant platform for ingesting data and
documents, running pipelines, analytics and machine learning, querying knowledge through RAG,
orchestrating controlled AI agents, and automating workflows. It is built as a portfolio-grade
engineering project with a strict **$0 budget**.

> **Project status: Milestone M0 (repository foundation).**
> No platform features are implemented yet. Every capability below is **Planned**.
> See the [feature status matrix](PROJECT_PLAN.md#4-feature-status-model-honesty-policy).

## Honesty policy

Every capability is labeled **Implemented**, **Demo/Mock**, **Optional real AI** or **Planned**
([ADR-0014](docs/adr/0014-feature-status-labeling.md)). The public demo will use a deterministic,
clearly labeled mock LLM provider; real local AI via Ollama is optional
([ADR-0007](docs/adr/0007-ai-provider-abstraction-and-demo-mode.md)). No paid API, paid service,
credit card or hosted AI provider is required ([ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md)).

## Architecture at a glance

- **Modular monolith** in Python/FastAPI with an API process and a worker process, with module
  boundaries enforced in CI ([ADR-0001](docs/adr/0001-modular-monolith.md)).
- **PostgreSQL 17 + pgvector** as the system of record, including a durable job queue
  ([ADR-0003](docs/adr/0003-postgresql-job-queue.md)).
- **Tenant isolation** through Row-Level Security, composite foreign keys and negative
  cross-tenant tests ([ADR-0002](docs/adr/0002-multi-tenant-isolation.md)).
- **Next.js + TypeScript** frontend with a client generated from the OpenAPI schema.
- **Local embeddings** (`bge-small-en-v1.5`, English only) and hybrid retrieval
  ([ADR-0006](docs/adr/0006-embedding-model.md)).

Full details are in [`PROJECT_PLAN.md`](PROJECT_PLAN.md), the
[architecture overview](docs/architecture/README.md) and the
[Architecture Decision Records](docs/adr/README.md).

## Repository layout

```
apps/            # web (Next.js, M3) and api entrypoints (M1)
packages/nexus/  # Python package: the modular monolith
scripts/         # cross-platform Python helper scripts (verify, check_env)
tests/           # repository-level tests (documentation hygiene)
docs/            # ADRs, architecture, runbooks
```

## Getting started (development)

Prerequisites: Python 3.12–3.13, Node.js 24, pnpm 11, Git. uv is invoked as `python -m uv`.
Full instructions: [local setup runbook](docs/runbooks/local-setup.md).

```bash
python scripts/check_env.py       # read-only environment report
python -m uv sync --frozen        # Python dev dependencies -> .venv (cache in .cache/uv)
pnpm install --frozen-lockfile    # JS dev tooling -> node_modules (store in .pnpm-store)
pnpm verify                       # all quality gates (same as CI)
```

## Quality gates

`pnpm verify` runs: uv lockfile check, ruff format and lint, mypy (strict), import-linter, pytest
with coverage, Prettier and ESLint. CI also runs gitleaks, pip-audit, pnpm audit and CodeQL.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
