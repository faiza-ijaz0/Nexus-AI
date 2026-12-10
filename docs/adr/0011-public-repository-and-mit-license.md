# ADR-0011: Public GitHub repository under the MIT License

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D8)
- **Related:** ADR-0012; PROJECT_PLAN.md §11, §16

## Context

The project is portfolio proof of work and must be visible. GitHub Actions is free for public repositories, and CodeQL code scanning is free for public repositories.

## Decision

1. Host the code in a **public GitHub repository** (created by the user; not yet created).
2. License: **MIT**. A `LICENSE` file is added in M0.
3. Obligations that follow from being public:
   - **No secrets** ever committed: `.env` git-ignored, `.env.example` only; secret scanning (gitleaks) in CI and GitHub push protection where available.
   - **Sample data and documents** in `data/samples/` must be redistributable; their source and license are recorded alongside them. No personal data.
   - **Model weights are not committed.** Third-party model licenses (e.g. `bge-small-en-v1.5`, any optional Ollama model) are documented in a `THIRD_PARTY.md` or README section.
   - Third-party dependency licenses must be MIT/BSD/Apache-2.0 compatible or explicitly reviewed (relevant for PDF parsing libraries).
4. No local machine details beyond what is needed for setup documentation (no usernames, emails or private paths beyond generic examples).

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Private repository | Limited Actions minutes; not visible as a portfolio |
| Apache-2.0 | Fine, but MIT chosen for simplicity |
| Copyleft (GPL/AGPL) | Not desired for a portfolio project |

## Consequences

- Free CI and security scanning; public scrutiny of code quality.
- Dependency and data licensing must be checked continuously.

## Verification

- `LICENSE` present (M0); gitleaks job in CI; license review checklist for new dependencies and sample data.
