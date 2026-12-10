# ADR-0014: Feature status labeling

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0007, ADR-0012; PROJECT_PLAN.md §4

## Context

The project must not create fake integrations or claim capabilities that do not work. Because the public demo uses deterministic mock generation and real AI is optional, users and reviewers must always be able to tell what is real.

## Decision

1. Every user-visible capability has exactly one status:
   - **Implemented** — real, functional, tested.
   - **Demo/Mock** — deterministic stand-in, clearly labeled.
   - **Optional real AI** — real model inference, available only when the operator configures local Ollama (or another optional operator-supplied endpoint).
   - **Planned** — not built; never presented as working.
2. The status matrix in `PROJECT_PLAN.md` §4 (and later the README) is the canonical list and is updated at the end of every milestone.
3. **Runtime labeling:**
   - AI responses include `generation.mode` (`"real"` | `"mock"`) and provider/model (ADR-0007).
   - The UI shows a **Demo/Mock** badge on mock output and a notice on features unavailable in the current deployment.
   - A capabilities endpoint (e.g. `GET /api/v1/capabilities`) reports which providers and features are active in the running environment.
4. UI elements for *Planned* features are not shown as functional (no dead buttons implying working features).
5. Documentation, screenshots and demo videos state which mode was used.

## Consequences

- Honest presentation; reviewers can verify claims.
- Small ongoing maintenance cost for the status matrix.

## Verification

- Milestone definition of done includes updating the matrix.
- Tests assert `generation.mode` on AI responses and the badge in the UI for mock mode.
- Capabilities endpoint covered by integration tests.
