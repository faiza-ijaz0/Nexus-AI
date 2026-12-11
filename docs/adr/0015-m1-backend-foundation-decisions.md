# ADR-0015: M1 backend foundation decisions

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0001, ADR-0002, ADR-0005, ADR-0008, ADR-0009, ADR-0011, ADR-0013; PROJECT_PLAN.md §5, §11, §12, M1

## Context

Milestone M1 builds the backend foundation: settings, IDs, errors, logging, the API process
and (from M1.5) the database layer. The M1 preflight left eight decisions open. The project
owner settled them before implementation. This ADR records them, together with the
implementation choices made in M1.1–M1.4 that later work must follow.

## Decision

### Decisions made by the project owner

1. **Database driver: `psycopg[binary]` 3.x.** The driver is licensed **LGPL-3.0-only**. The
   project accepts this: NEXUS AI depends on psycopg as an unmodified, separately installed
   library and does not copy or vendor its code, which the LGPL permits for MIT-licensed
   applications. psycopg's license is listed in the third-party notices when the driver is
   added (M1.5), and a modified copy of psycopg is never distributed.
2. **API process package: `apps/api`** (distribution `nexus-api`, import package `nexus_api`).
   It is the composition root. It imports the modules of the `nexus` package and wires them into
   one FastAPI application. It sits outside `nexus`, so the module-direction rule
   (ADR-0001) never has to make an exception for a component that imports every module.
3. **Database bootstrap: a reviewed SQL script with no passwords.** It creates the roles and the
   `nexus_dev` database (M1.5). The project owner runs it and sets passwords interactively with
   psql `\password`, so no password is ever written to a file or a command line.
4. **Logging: `structlog`**, rendering structlog and standard-library records through one
   pipeline.
5. **Migration linter: deferred to M2**, when the first tenant-scoped tables exist.
6. **CI database image: `pgvector/pgvector:pg17`, pinned by digest.**
7. **Integration tests skip locally until the database is bootstrapped.** CI sets
   `NEXUS_REQUIRE_DB_TESTS=1`, which turns a skip into a failure.
8. **Development server: `127.0.0.1:8000`.**

### Implementation decisions (M1.1–M1.4)

- **IDs:** UUIDv7 per RFC 9562 (method 1, 42-bit monotonic counter), generated in the
  application (`nexus.core.domain.ids`).
- **Errors:** typed domain errors with stable codes and no HTTP knowledge
  (`nexus.core.domain.errors`). The API maps them to RFC 9457 problem documents. Problem types
  are documented in [docs/api/problems.md](../api/problems.md). Clients branch on `code`.
  Submitted input, raw paths, stack traces and exception messages are never returned. A missing
  route and a missing (or other tenant's) resource produce the same document (ADR-0002).
- **Settings:** `pydantic-settings`, environment variables with prefix `NEXUS_` plus an optional
  git-ignored `.env`. `PG*` variables and connection-string variables are never read. Port 5433
  is refused everywhere. In development and test, hosts must be loopback and database and role
  names must start with `nexus_` (ADR-0013). Passwords are `SecretStr`, or a password file, and
  validation errors never echo input.
- **Request context:** a pure-ASGI middleware validates or generates `X-Request-ID`, binds it in a
  context variable, writes one access-log line (matched route template, or `unmatched`; never
  the raw path or query string) and is the last-resort error
  boundary. Unhandled exceptions become a generic 500 problem that still carries the request ID.
- **Log redaction:** a processor masks sensitive keys, secret objects and credentials embedded in
  text, including formatted tracebacks. This is defense in depth; code must still not log
  secrets.
- **Windows event loop:** the server runs on `asyncio.SelectorEventLoop` on Windows (passed to
  `asyncio.run` through `loop_factory`; no global policy change), because psycopg's async mode
  does not support the Proactor loop.
- **Server hardening:** uvicorn binds loopback by default and sends no `Server` header. It does not
  trust proxy headers and uses NEXUS logging. Interactive API docs are disabled in production.
- **Test client:** Starlette 1.x builds its TestClient on `httpx2` (maintained by Pydantic). It
  is a development dependency only.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| asyncpg instead of psycopg | Owner decision 1; psycopg 3 supports both sync and async with one driver, which Alembic and scripts also use |
| API factory inside `nexus.core` | `core` may not import other modules; the composition root must import all of them |
| `DATABASE_URL` / libpq `PG*` variables | Ambient variables could silently target another cluster (ADR-0013) |
| stdlib `logging` only | No structured context binding; JSON rendering and redaction would be hand-written |
| `BaseHTTPMiddleware` for request context | Buffers streaming responses and has known context-variable pitfalls |
| Echo the request path in `instance` | Paths can contain identifiers or tokens supplied by the caller |
| Global `WindowsSelectorEventLoopPolicy` | Process-wide side effect; event-loop policies are deprecated in recent Python versions |

## Consequences

- The `nexus` package has runtime dependencies on `pydantic-settings`, `structlog` and `fastapi`;
  `nexus-api` adds `uvicorn`. `psycopg`, SQLAlchemy and Alembic arrive in M1.5–M1.6.
- The LGPL-3.0 obligation applies when NEXUS AI is distributed with psycopg: keep psycopg a
  separately replaceable dependency and include its license notice.
- Every new endpoint error must use a documented problem type, or `about:blank` for a plain HTTP
  error. A new domain error code needs a catalogue entry and a section in `docs/api/problems.md`.
- `/health/ready` (database check) follows in M1.6.

## Verification

- Unit tests cover the settings guards (port 5433, loopback, `nexus_` prefixes, ignored `PG*`
  variables, secret masking), UUIDv7 ordering, redaction, the middleware and the problem mapping.
- `apps/api/tests` cover the app factory, `/health/live` and the server entry point, including the
  Windows event-loop selection, without opening a socket.
- A test checks that every problem type in the catalogue has a section in `docs/api/problems.md`.
- import-linter and the grimp architecture test keep module boundaries.
