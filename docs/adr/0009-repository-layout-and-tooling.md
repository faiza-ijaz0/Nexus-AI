# ADR-0009: Repository location and monorepo tooling

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D6)
- **Related:** ADR-0001, ADR-0010, ADR-0013; PROJECT_PLAN.md §13

## Context

The original working folder `C:\Nexus AI` contains a space, which breaks or complicates some build tools and scripts. Windows path-length limits are not enabled on this machine. The project has a Python backend and a TypeScript frontend that share an API contract. `make` is not available on Windows here.

## Decision

1. **Repository path:** `C:\dev\nexus-ai` (no spaces, short). `C:\Nexus AI` is left untouched; moving or renaming directories always requires user approval.
2. **Monorepo** with:
   - **uv workspace** for Python (`packages/nexus`, entrypoints under `apps/api`), `uv.lock` committed.
   - **pnpm workspace** for TypeScript (`apps/web`, `packages/api-client`), `pnpm-lock.yaml` committed, pnpm version pinned via `packageManager`.
3. **Task running:** root `package.json` scripts (e.g. `pnpm verify`) that call `uv run …` and pnpm tasks; helper scripts written in **Python** (cross-platform) under `scripts/`. No Makefiles, no PowerShell-only or bash-only required scripts.
4. **uv invocation:** uv is installed but its Scripts directory is not on PATH. Until the user decides otherwise (deferred to M0), project scripts invoke `python -m uv`. `UV_PYTHON_DOWNLOADS=never` is used locally.
5. **Line endings:** `.gitattributes` with `* text=auto eol=lf` (binary types marked), independent of the global `core.autocrlf` setting; `.editorconfig` for editors.
6. **Generated code:** the TypeScript API client is generated from the FastAPI OpenAPI schema and checked for drift in CI.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Keep `C:\Nexus AI` | Space in path; tooling risk |
| Poetry / pip-tools | uv is already installed, faster, and supports workspaces and lockfiles |
| npm / yarn | pnpm is installed and efficient; yarn shim is broken |
| Makefile / justfile | `make`/`just` not installed; would add a prerequisite |

## Consequences

- Single repository, single PR for cross-stack changes; contract drift caught automatically.
- Contributors need both uv and pnpm.

## Verification

- M0: `pnpm verify` runs identically on Windows and in Linux CI.
- `git ls-files --eol` shows LF-normalized text files.
