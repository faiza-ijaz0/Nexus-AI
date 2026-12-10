## Summary

<!-- What does this change do and why? Link the milestone (M0–M13) and any ADR. -->

## Feature status

<!-- Which capabilities change status? (Implemented / Demo/Mock / Optional real AI / Planned)
     Update PROJECT_PLAN.md §4 if any status changes. -->

## Checklist

- [ ] `pnpm verify` passes locally
- [ ] Failure paths are tested, not only happy paths
- [ ] New tenant-owned tables have RLS, FORCE RLS, composite FKs and isolation tests (ADR-0002)
- [ ] Migrations are forward-only / expand-contract (ADR-0008)
- [ ] No secrets, personal data or non-redistributable sample data added (ADR-0011)
- [ ] No mock behaviour presented as real; `generation.mode` set on AI output (ADR-0014)
- [ ] ADR added or updated for significant decisions
- [ ] Docs and runbooks updated
