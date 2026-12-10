# ADR-0013: Local environment isolation (PulseDesk exclusion)

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0005, ADR-0009; PROJECT_PLAN.md §2 (C6), §14, §15.3

## Context

The development machine also hosts **PulseDesk**, an unrelated application with its own embedded PostgreSQL cluster on **port 5433** (data under the user's local application data). Database tooling with defaults, environment variables or broad cleanup commands could accidentally affect it.

## Decision

1. NEXUS AI **never touches** PulseDesk: not its files, data directories, databases, port 5433, services, processes, environment variables or Git repositories. No reads, writes, connections, restarts or cleanup.
2. All NEXUS configuration names the database host and port **explicitly** (`127.0.0.1:5432`). NEXUS tooling does not rely on PostgreSQL defaults or ambient `PG*` environment variables; scripts clear or ignore them when invoking `psql`/`pg_dump`.
3. **Guards in code:**
   - The settings loader and all scripts **refuse port 5433**.
   - The test harness creates/drops only databases prefixed `nexus_test_`; any other name aborts.
   - Bootstrap scripts create only `nexus_*` roles and databases and refuse to alter anything else.
   - Cleanup scripts operate only inside `C:\dev\nexus-ai`.
4. NEXUS does not modify global machine settings (PATH, registry, services, global Git config) without explicit user approval.
5. Redis usage locally is confined to a NEXUS key prefix and a configured logical database index; no `FLUSHALL`.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Rely on developer care only | Single mistake could damage another application's data |

## Consequences

- Slightly more explicit configuration; safer automation.

## Verification

- Unit tests for the guards (port 5433 rejected; non-`nexus_test_` database names rejected; non-`nexus_` role names rejected).
- Code review checklist item for any script touching databases, services or the filesystem.
