# ADR-0003: PostgreSQL-backed durable job queue

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D1)
- **Related:** ADR-0002, ADR-0012; PROJECT_PLAN.md §8, §15.5

## Context

Ingestion, embedding, training, pipelines, agents and workflows need reliable background execution with retries and idempotency. Constraints:

- Local development is Windows without Docker. RQ requires `fork` (unsupported on Windows); Celery's Windows support is unofficial.
- Free-tier hosted Redis offerings meter commands, which a polling queue consumes continuously.
- Enqueueing must be atomic with the business write that causes it.

## Decision

1. Jobs are stored in PostgreSQL (`jobs`, `job_attempts`, `schedules`, `schedule_fires`), owned by the `jobs` module. Implementation is an internal module behind a `JobQueue` interface (a library may be adopted inside the adapter if it meets these requirements; that choice is recorded in M4).
2. **Transactional enqueue:** jobs are inserted in the same transaction as the triggering business write.
3. **Claiming:** batch claim via `UPDATE … WHERE id IN (SELECT … FOR UPDATE SKIP LOCKED LIMIT n) RETURNING …`, ordered by priority then `run_at`.
4. **Leases:** `lease_owner`, `lease_expires_at`; periodic heartbeat; a reaper re-queues expired leases.
5. **At-least-once delivery.** Handlers **must be idempotent**; this is a review requirement and is tested per handler.
6. **Idempotent enqueue:** `UNIQUE (org_id, kind, idempotency_key)`.
7. **Retries:** exponential backoff with full jitter and cap; per-kind `max_attempts`; retryable vs permanent error classification; exhausted jobs move to `dead` and can be re-driven manually.
8. **Cancellation:** cooperative flag checked by handlers.
9. **Scheduling:** `schedule_fires` has `UNIQUE (schedule_id, fire_at)` so concurrent schedulers enqueue each fire once.
10. **Wake-up:** `LISTEN/NOTIFY` on a direct connection where available, with polling fallback.
11. **Tenancy:** each job has `org_id`. The `nexus_worker` role may claim across tenants via a dedicated `jobs` policy; the handler then runs in a new transaction with `app.current_org_id` set to the job's tenant (ADR-0002).
12. **Process modes:** standalone worker process, or embedded worker within the API process for free hosts without background workers.
13. **Redis's role** is limited to rate limiting, caching and progress pub/sub. Redis is optional; Postgres fallbacks exist for each use.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Celery + Redis | Unofficial Windows support; separate broker state not atomic with DB writes |
| RQ | Requires `fork`; does not run natively on Windows |
| arq (Redis, asyncio) | Works on Windows, but loses transactional enqueue and burns free-tier Redis quotas |
| Cloud queues | Paid or card-gated; violates $0 constraint |

## Consequences

- One fewer required infrastructure dependency; jobs are backed up and restored with the database.
- Throughput is bounded by Postgres; adequate for this platform's scale. Queue tables need index and vacuum attention (partial indexes on active statuses; retention/cleanup job for finished rows).
- Handler idempotency is a permanent engineering obligation.

## Verification

- Tests: worker killed mid-job → lease expires → job completes once without duplicate effects; duplicate idempotency key → single job; backoff schedule; dead-lettering; single schedule fire with two schedulers; tenant context set correctly inside handlers; no cross-tenant job visibility via API.
