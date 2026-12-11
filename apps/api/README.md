# `nexus_api`: API composition root

The API process for NEXUS AI ([ADR-0015](../../docs/adr/0015-m1-backend-foundation-decisions.md)).
It wires the modules of the [`nexus`](../../packages/nexus/README.md) package into one FastAPI
application. It lives outside the `nexus` package so that the module-boundary rules
(ADR-0001) are not broken by a component that must import every module.

**Status (M1):** app factory, RFC 9457 problem responses, request context middleware and
`GET /health/live`. Readiness (`/health/ready`) arrives with the database layer in M1.6.

## Run locally

```powershell
python -m uv run --frozen nexus-api
```

- Binds to `127.0.0.1:8000` by default (`NEXUS_API_HOST`, `NEXUS_API_PORT`); in development
  the host must be a loopback address (ADR-0013).
- On Windows the server runs on a `SelectorEventLoop`, which psycopg's async mode requires
  (Windows' default Proactor loop is not supported by psycopg).
- Auto-reload is not provided by this entry point.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live` | Process liveness; no dependency checks |
| GET | `/docs`, `/openapi.json` | API documentation (disabled when `NEXUS_ENV=production`) |

Errors use `application/problem+json`; see [docs/api/problems.md](../../docs/api/problems.md).
