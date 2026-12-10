# Contributing

## Workflow

- `main` is always releasable and protected; changes land through pull requests with green CI.
- Branch names: `<type>/<short-description>`, for example `feat/m2-session-auth` or `docs/adr-0015`.
- Work in milestones ([PROJECT_PLAN.md §17](PROJECT_PLAN.md#17-milestone-roadmap)). Each
  milestone ends with a verification report.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <imperative summary, <= 72 chars>

<body: what and why>
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`.
Scopes: a module name (`identity`, `jobs`, ...), `web`, `repo`, `adr`, `deps`.

## Before opening a pull request

```bash
pnpm verify
```

Then complete the checklist in the pull request template, including the
[definition of done](PROJECT_PLAN.md#156-definition-of-done-every-milestone).

## Architecture decisions

Significant decisions need an ADR ([docs/adr](docs/adr/README.md)). Accepted ADRs are
immutable; supersede them with a new ADR instead.

## Ground rules

- No secrets, personal data or non-redistributable data in the repository.
- No mock behaviour presented as real ([ADR-0014](docs/adr/0014-feature-status-labeling.md)).
- No paid or card-gated services ([ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md)).
- Tooling never touches resources outside this project
  ([ADR-0013](docs/adr/0013-local-environment-isolation.md)).
