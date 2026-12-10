# ADR-0001: Modular monolith with enforced module boundaries

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** PROJECT_PLAN.md §5, §6

## Context

NEXUS AI spans identity, data pipelines, ML, RAG, agents and workflows. It is built by a single developer on a $0 budget, runs locally without Docker, and must deploy on free tiers that typically allow one or two small services. Microservices would multiply deployment units, network failure modes and operational cost without a scaling need that justifies them.

## Decision

- Build **one Python package (`nexus`)** deployed as two process types: **API** (FastAPI) and **worker**, plus a **Next.js** frontend.
- Organize by **business module** (`core`, `identity`, `storage`, `jobs`, `datasets`, `pipelines`, `analytics`, `ml`, `ai`, `knowledge`, `agents`, `workflows`, `evaluation`, `observability`), each layered `domain → application → infrastructure → api`.
- Modules interact **only through `nexus.<module>.application`** public interfaces. No module reads or writes another module's tables.
- Boundaries are enforced in CI with **`import-linter`** contracts (layers, independence, forbidden imports).
- A module may be extracted into a service only after measured evidence (load, team ownership, isolation need) and a new ADR.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Microservices from day one | Operational overhead, distributed failure modes, exceeds free-tier service counts, no current scaling need |
| Unstructured monolith (layered by technical type only) | Erodes boundaries; hard to extract or reason about tenant/data ownership |
| Separate repositories per component | Coordination overhead for one developer; contract drift |

## Consequences

- Simple deployment and local development; transactional consistency across modules within one database.
- Discipline needed: boundary rules must be enforced automatically or they will erode.
- Shared database means schema ownership must be explicit per module (documented in the module catalogue).

## Verification

- `import-linter` runs in `pnpm verify` and CI; a deliberate violation must fail it (checked in M0).
- Code review checklist item: no cross-module table access.
