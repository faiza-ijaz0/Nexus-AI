# Architecture Decision Records

ADRs record significant, binding decisions for NEXUS AI. Format: [`0000-template.md`](0000-template.md).

Rules:

- An ADR is **immutable once Accepted**. To change a decision, write a new ADR that supersedes it and set the old one's status to `Superseded by ADR-XXXX`.
- `PROJECT_PLAN.md` summarizes ADRs; if they disagree, the ADR wins and the plan must be corrected.
- Numbering is sequential and never reused.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-modular-monolith.md) | Modular monolith with enforced module boundaries | Accepted | 2026-12-10 |
| [0002](0002-multi-tenant-isolation.md) | Multi-tenant isolation with PostgreSQL RLS, composite FKs and negative tests | Accepted | 2026-12-10 |
| [0003](0003-postgresql-job-queue.md) | PostgreSQL-backed durable job queue | Accepted | 2026-12-10 |
| [0004](0004-backend-owned-authentication.md) | Backend-owned authentication with HttpOnly sessions and API keys | Accepted | 2026-12-10 |
| [0005](0005-postgresql-17-and-pgvector.md) | PostgreSQL 17 on port 5432 and pgvector via VS 2022 Build Tools | Accepted | 2026-12-10 |
| [0006](0006-embedding-model.md) | Embedding model `bge-small-en-v1.5` (384 dims, English only) | Accepted | 2026-12-10 |
| [0007](0007-ai-provider-abstraction-and-demo-mode.md) | AI provider abstraction; FakeProvider as demo default; Ollama optional | Accepted | 2026-12-10 |
| [0008](0008-forward-only-migrations-and-recovery.md) | Forward-only migrations, expand/contract and recovery strategy | Accepted | 2026-12-10 |
| [0009](0009-repository-layout-and-tooling.md) | Repository location and monorepo tooling | Accepted | 2026-12-10 |
| [0010](0010-runtime-versions.md) | Runtime versions: Python 3.12–3.13, Node 24 LTS | Accepted | 2026-12-10 |
| [0011](0011-public-repository-and-mit-license.md) | Public GitHub repository under the MIT License | Accepted | 2026-12-10 |
| [0012](0012-zero-budget-deployment-strategy.md) | $0 deployment strategy | Accepted | 2026-12-10 |
| [0013](0013-local-environment-isolation.md) | Local environment isolation (PulseDesk exclusion) | Accepted | 2026-12-10 |
| [0014](0014-feature-status-labeling.md) | Feature status labeling (Implemented / Demo/Mock / Optional real AI / Planned) | Accepted | 2026-12-10 |
| [0015](0015-m1-backend-foundation-decisions.md) | M1 backend foundation decisions | Accepted | 2026-12-10 |
