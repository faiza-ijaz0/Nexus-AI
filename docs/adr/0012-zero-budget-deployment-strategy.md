# ADR-0012: $0 deployment strategy

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner
- **Related:** ADR-0003, ADR-0004, ADR-0006, ADR-0007, ADR-0011; PROJECT_PLAN.md §18

## Context

The public demo must cost $0. Free tiers change frequently. As of mid-2026 (to be re-verified), free offerings commonly impose sleeping/cold starts, ~0.5 GB database storage, small RAM, no free background workers, and some require a credit card on file. The local system must remain the full, authoritative environment.

## Decision

1. **Hard rule:** no mandatory paid API, paid service, subscription, credit card or hosted AI provider. Any candidate requiring a payment method is rejected, even if usage would be free.
2. **Topology:**
   - Web: Next.js on a free static/serverless host (primary candidate: Vercel Hobby, permitted for non-commercial portfolio use).
   - Browser calls only the web origin; `/api/*` is rewritten/proxied to the API so session cookies stay first-party (ADR-0004).
   - API: one container on a free CPU host (primary candidate: Hugging Face Spaces Docker; alternative: Render free web service), running the **embedded worker** (ADR-0003).
   - Database: free PostgreSQL with pgvector (primary candidate: Neon free; alternative: Supabase free).
   - Redis: **not required**; Postgres fallbacks for rate limiting and progress. A free Redis may be added only if it requires no card.
   - Blobs: small blobs stored in PostgreSQL with strict size caps (or a no-card free object store if verified).
   - LLM: **FakeProvider (Demo/Mock)** only. No hosted inference (ADR-0007).
   - Scheduled maintenance (demo reset, keep-alive where permitted by provider terms): GitHub Actions cron on the public repository.
3. **Demo mode:** sandbox organizations with quotas and TTL, seed data with **precomputed real embeddings**; query embeddings computed in-process if host memory allows, otherwise retrieval falls back to full-text search and the UI states this.
4. **Portability:** the API is a standard container and the database is plain PostgreSQL, so providers can be swapped without code changes.
5. **Re-verification gate:** at M13, each chosen provider's current terms (card requirement, limits, sleep policy, acceptable use) are verified and recorded with the date in the deployment runbook before any account is created. The user creates all accounts.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Oracle Cloud Always Free, Google Cloud Run, Fly.io | Require a payment method (as last known) |
| Running Ollama in the demo | RAM/CPU limits and cold starts make it unreliable; hosted inference not allowed as a requirement |
| Separate free worker service | Typically not available free; embedded worker suffices for demo scale |

## Consequences

**Known limitations to document publicly:** cold starts (up to ~1 minute), sleeping services, ~0.5 GB database cap, small upload/row limits, mock AI generation, possible full-text-only retrieval fallback, no SLA, demo data resets.

## Verification

- M13 checklist: every provider verified as no-card and recorded with date; cold-start end-to-end test passes; all AI output in the demo shows the Demo/Mock badge; README limitations match observed behaviour.
