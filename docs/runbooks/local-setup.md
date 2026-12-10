# Runbook: local development setup (Windows, no Docker)

Applies from milestone M0. Later milestones extend this runbook (database bootstrap in M1,
pgvector in M7, Ollama optional from M6).

## Safety rules (ADR-0013)

- Work only inside `C:\dev\nexus-ai`.
- **Never** connect to or modify the PostgreSQL cluster on port **5433** (another
  application's embedded database), its files, services or environment variables.
- NEXUS configuration always names `127.0.0.1:5432` explicitly.
- Do not change PATH, the registry, services or global Git configuration for this project.

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | 3.12–3.13 (3.13 used locally) | `python` on PATH |
| uv | 0.12+ | Installed as a Python module and always invoked as `python -m uv` |
| Node.js | 24.x | |
| pnpm | 11.x | Version pinned in `package.json` (`packageManager`) |
| Git | 2.4x+ | Line endings handled by `.gitattributes` |

Check them without changing anything:

```powershell
python scripts/check_env.py
```

## Install development dependencies (project-local)

```powershell
python -m uv sync --frozen        # creates .venv\ ; uv cache in .cache\uv\
pnpm install --frozen-lockfile    # creates node_modules\ ; pnpm store in .pnpm-store\
```

uv never downloads a Python interpreter for this project (`python-downloads = "never"` in
`pyproject.toml`). Both caches live inside the repository and are git-ignored.

## Everyday commands

| Command | Purpose |
|---|---|
| `pnpm verify` | All quality gates, identical to CI |
| `pnpm verify:py` / `pnpm verify:js` | One check group |
| `pnpm format` | Apply ruff and Prettier formatting |
| `python -m uv run pytest` | Tests only |
| `python -m uv run lint-imports` | Module boundary contracts only |

## Adding dependencies

```powershell
python -m uv add --package nexus-ai <pkg>   # runtime dependency of the nexus package
python -m uv add --dev <pkg>                # shared development tool
pnpm add -D -w <pkg>                        # root JS dev tool
```

Before adding a Python dependency, confirm it ships wheels for Windows x64 and Linux on
Python 3.12 and 3.13 (ADR-0010) and has a compatible license (ADR-0011).

## Troubleshooting

- **`python -m uv` writes "Resolved N packages" in red in PowerShell:** uv logs to stderr,
  which PowerShell 5.1 shows as an error record. Check the exit code; output is informational.
- **Removing all local installs:** delete `.venv\`, `node_modules\`, `.cache\` and
  `.pnpm-store\` inside the repository; nothing outside it is affected.
