# ADR-0005: PostgreSQL 17 on port 5432 and pgvector via VS 2022 Build Tools

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D3)
- **Related:** ADR-0002, ADR-0006, ADR-0013; PROJECT_PLAN.md §7, §14

## Context

Inspection on 2026-12-10 found:

- PostgreSQL **17.11** installed at `C:\Program Files\PostgreSQL\17`, running as Windows service `postgresql-x64-17`, listening on `127.0.0.1:5432`. Its `bin\` directory is not on PATH.
- A **separate** PostgreSQL cluster on port **5433** belonging to PulseDesk (`…\PulseDesk\pgdata`). This must never be touched (ADR-0013).
- **pgvector is not installed** in PG17.
- No C/C++ toolchain (no Visual Studio, `nmake` or `cl`).
- Docker is not installed.

## Decision

1. NEXUS AI uses the existing **PostgreSQL 17 service on `127.0.0.1:5432`** for local development. CI uses the `pgvector/pgvector:pg17` container so major versions match.
2. **pgvector** will be installed locally by building it with **Visual Studio 2022 Build Tools (C++ workload, free)** using the upstream Windows instructions (`nmake /F Makefile.win` from an x64 Native Tools prompt with `PGROOT` pointing to PG17), then installing into PG17 (requires administrator rights).
3. **Nothing is installed yet.** Installation is prerequisite P5, executed only with explicit approval, required by M7 and recommended earlier to de-risk.
4. The `vector` extension is created by a migration only from M7 onward, so M0–M6 do not depend on pgvector locally.
5. Scripts reference PostgreSQL binaries through an explicit configured path (e.g. `NEXUS_PG_BIN`) rather than changing the system PATH.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Prebuilt third-party pgvector binaries | Unverified provenance |
| WSL2 distribution with its own PostgreSQL | No distro installed; adds a second environment; kept as fallback if the Windows build fails (separate approval) |
| Docker | Not installed |
| Remote free-tier database for development | Network dependency; slower tests; free-tier limits; not suitable as the primary dev DB |

## Consequences

- Zero new database server installs; reuses a working service.
- A one-time native build step; must be redone when PG17 or pgvector is upgraded.
- Local and CI versions aligned at PG17.

## Verification

- After P5: `SELECT extversion FROM pg_extension WHERE extname = 'vector'` in `nexus_dev` returns the installed version.
- CI migration job creates the extension successfully in the container.
- All tooling connects to `127.0.0.1:5432` explicitly (ADR-0013 guards).
