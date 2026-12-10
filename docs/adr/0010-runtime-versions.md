# ADR-0010: Runtime versions — Python 3.12–3.13, Node 24 LTS

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D7)
- **Related:** ADR-0009; PROJECT_PLAN.md §14.1, §16

## Context

Inspection on 2026-12-10: Python 3.13.14 is the only installed interpreter; Node 24.18.0 and pnpm 11.21.0 are installed. The data/ML stack (numpy, pandas, scikit-learn, statsmodels, onnxruntime) must have wheels for the chosen Python versions. No interpreter downloads are permitted without approval.

## Decision

1. Python: `requires-python = ">=3.12,<3.14"`. Local development uses the **installed Python 3.13**. `.python-version` pins `3.13`.
2. CI tests Python **3.12 and 3.13** (matrix) to keep the lower bound honest.
3. Node: **24 LTS** (`engines.node >= 24`), pnpm pinned through `packageManager` to the installed major version (11).
4. Dependency upgrades go through lockfile changes reviewed in PRs; Dependabot proposes updates.
5. Before adding any dependency, confirm it provides wheels (or pure-Python builds) for Windows x64 and Linux on Python 3.12 and 3.13.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Pin to 3.12 only | Would require installing another interpreter |
| Allow 3.14 | Ecosystem wheel availability not guaranteed for the data/ML stack |

## Consequences

- No new interpreter install needed locally.
- Native-wheel availability is checked as part of dependency review.

## Verification

- CI matrix green on 3.12 and 3.13.
- `uv sync` locally succeeds on 3.13 without downloading an interpreter.
