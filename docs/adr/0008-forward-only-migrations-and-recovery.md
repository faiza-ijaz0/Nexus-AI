# ADR-0008: Forward-only migrations, expand/contract and recovery strategy

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0002, ADR-0005, ADR-0012; PROJECT_PLAN.md §7.5

## Context

Downgrade migrations that drop columns or tables destroy data and are rarely tested realistically. The project requires that destructive downgrades never be necessary, while still providing safe recovery paths. Free-tier databases may offer limited or no point-in-time restore.

## Decision

1. **Forward-only.** Alembic manages schema. Downgrade migrations are **not required** and are **never run** against non-disposable databases. A `downgrade()` may be implemented only when it is non-destructive; otherwise it raises an error pointing to the recovery runbook.
2. **Expand → migrate → contract.** Breaking changes are split across releases:
   - *Expand:* add new nullable columns/tables/indexes; code writes both shapes if needed.
   - *Migrate:* backfill in batches (as jobs or migration batches with bounded transactions).
   - *Contract:* remove old structures only in a later release after verifying nothing reads them.
3. **Lock safety:** migrations set `lock_timeout` and `statement_timeout`; large-table indexes use `CREATE INDEX CONCURRENTLY` outside a transaction; constraints added as `NOT VALID` then `VALIDATE CONSTRAINT` where appropriate.
4. **RLS in migrations:** every new tenant table is created with RLS enabled + forced and its policies in the **same** migration (ADR-0002).
5. **Backups before change:** before migrating any non-disposable database, take a logical backup (`pg_dump -Fc`) and record the current revision. In the deployed demo, also use any restore capability the free provider offers (verified at M13; not assumed).
6. **Recovery order:**
   1. Roll forward with a corrective migration (preferred).
   2. Restore from the pre-migration backup into a new database, verify, then switch.
   3. Provider-level restore, if available on the free plan.
7. **Disposable databases** (`nexus_test_*`, CI) may be dropped and recreated freely.
8. **Data migrations** are idempotent and resumable.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Mandatory up/down for every migration | Down migrations are destructive or untested; false sense of safety |
| Schema auto-sync from models | Unreviewed, unsafe DDL |

## Consequences

- Schema evolution is slower but safe; contract steps require tracking.
- Application code must tolerate the expanded schema during transitions.
- A recovery runbook (`docs/runbooks/migrations-and-recovery.md`) is a deliverable of M1.

## Verification

- CI: upgrade empty → head; upgrade previous-release snapshot (with seed data) → head; `alembic check` reports no drift; migration linting for dangerous operations (open-source tool selected in M1).
- Review checklist: expand/contract respected, RLS in the same migration, timeouts set.
- Recovery drill (restore a `pg_dump` into a fresh database) documented and executed before M13.
