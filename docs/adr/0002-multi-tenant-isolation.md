# ADR-0002: Multi-tenant isolation with PostgreSQL RLS, composite FKs and negative tests

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0003, ADR-0004, ADR-0008; PROJECT_PLAN.md §7.2, §15.4

## Context

NEXUS AI is multi-tenant SaaS. A single missed `WHERE org_id = …` in application code must not expose another organization's data. Free-tier databases make schema-per-tenant or database-per-tenant impractical.

## Decision

**Model:** shared database, shared schema. The tenant is the **organization** (`org_id`).

1. **Tenant columns.** Every tenant-owned table has `org_id uuid NOT NULL` and `UNIQUE (org_id, id)`.
2. **Composite foreign keys.** Child tables reference parents with `FOREIGN KEY (org_id, parent_id) REFERENCES parent (org_id, id)`, making cross-tenant references impossible at the database level.
3. **Row-Level Security.** `ENABLE ROW LEVEL SECURITY` **and** `FORCE ROW LEVEL SECURITY` on every tenant-owned table. Policies for `SELECT`, `INSERT`, `UPDATE`, `DELETE` require `org_id = current_setting('app.current_org_id', true)::uuid` (with `WITH CHECK` on writes).
4. **Fail closed.** If `app.current_org_id` is unset, the comparison yields NULL and no rows are visible or writable.
5. **Transaction-scoped context.** The application sets the tenant with `set_config('app.current_org_id', <uuid>, true)` at the start of every transaction (transaction-local, safe with transaction-mode connection poolers). Context is never set at session level.
6. **Database roles.**
   - `nexus_owner`: owns all schema objects; runs migrations; never used at runtime.
   - `nexus_app`: API runtime; `NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE`; DML privileges only.
   - `nexus_worker`: worker runtime; same restrictions; additionally one narrowly scoped policy on `jobs` that permits claiming/leasing rows across tenants (see ADR-0003). Job handlers run in a separate transaction under the job's `org_id` context.
   - `postgres` superuser: used only by the user for one-time bootstrap (creating roles and the database).
7. **Global (non-tenant) tables** — `users`, `sessions`, and the identity lookup needed before a tenant is selected — are protected by user-context policies (`app.current_user_id`) and application checks. `organizations` and `memberships` rows are visible only to members. Each global table's policy is documented next to its migration.
8. **API semantics.** Accessing another tenant's resource returns **404**, never 403, to avoid existence disclosure.
9. **Cross-tenant maintenance** (e.g. data migrations spanning tenants) is an explicit, reviewed exception run as `nexus_owner` in a migration or runbook, never from request-serving code.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Application-level filtering only | One missed filter = data breach; no defense in depth |
| Schema per tenant | Migration fan-out, catalog bloat, poor fit for free-tier databases |
| Database per tenant | Impossible on free tiers; operationally heavy |
| Session-level `SET app.current_org_id` | Leaks across pooled connections |

## Consequences

- Two independent isolation layers (application RBAC + database RLS) plus referential guarantees.
- Every query runs inside a transaction with tenant context; tooling (session factory, job runner) must make this the default path.
- Slight query overhead from RLS predicates; indexes must lead with `org_id` where appropriate.
- Superuser/owner connections bypass or complicate RLS, so they are excluded from runtime.

## Verification

- **Negative cross-tenant suite** for every tenant table (discovered via schema introspection): invisibility, zero-row update/delete, rejected cross-tenant insert, composite FK rejection, fail-closed without context.
- **Introspection test**: every table with `org_id` has RLS enabled, FORCE RLS, and policies; CI fails otherwise.
- **API-level tests**: cross-tenant resource IDs return 404; API keys are org-bound.
- Runtime role attributes (`NOBYPASSRLS`, non-owner) asserted in tests.
