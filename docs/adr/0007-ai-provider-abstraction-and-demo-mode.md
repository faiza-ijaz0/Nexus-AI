# ADR-0007: AI provider abstraction; FakeProvider as demo default; Ollama optional

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D5)
- **Related:** ADR-0006, ADR-0012, ADR-0014; PROJECT_PLAN.md §9

## Context

The machine has no GPU; local LLMs will be slow. Free hosting cannot run meaningful LLM inference reliably, and hosted inference APIs must not become a requirement. Tests must be deterministic. The project must never imply real AI where none runs.

## Decision

1. Define provider-agnostic ports in the `ai` module:
   - `ChatModel`: `generate`, `stream`, `generate_structured(schema)`, `generate_with_tools(tools)`.
   - `EmbeddingModel`: `embed_documents`, `embed_query` (default implementation: ADR-0006).
2. Adapters:
   - **`FakeProvider`** — deterministic and offline. **Default** for tests and the **public demo**. Labeled **Demo/Mock**.
   - **`OllamaProvider`** — real local inference. **Optional**; enabled only when an operator configures a reachable Ollama.
   - **`OpenAICompatibleProvider`** — optional, operator-supplied endpoint (e.g. LM Studio, llama.cpp server). Never configured by default, never required, never part of the deployment plan.
3. **Hosted inference is never a deployment requirement.**
4. Every AI result carries `generation: { provider, model, mode }` where `mode ∈ {"real", "mock"}`; the UI shows a visible **Demo/Mock** badge whenever `mode = "mock"`.
5. **FakeProvider behaviour is specified, not ad hoc:**
   - RAG answers are **extractive**: assembled from the actually retrieved chunks with real citations, explicitly labeled as mock generation.
   - Structured outputs come from registered, schema-valid fixtures keyed by prompt ID; otherwise a deterministic schema-valid instance.
   - Tool-using/agent flows follow scripted, deterministic plans.
   - Same input → same output.
6. **Structured output pipeline:** Pydantic model → JSON Schema → provider constraint where supported → validation → at most one repair attempt → typed failure.
7. Every call is traced in `llm_calls` (provider, model, mode, prompt version, latency, token counts if reported, outcome).
8. Provider selection is configuration-driven per environment, and may be overridden per organization only among providers the operator has enabled.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Hosted LLM API as default | Cost/card/quotas; violates constraints |
| Ollama in the public demo | No free host runs it reliably; cold starts and RAM limits |
| No mock at all | Public demo would have no AI features; tests nondeterministic |

## Consequences

- The platform is fully functional and testable offline; real AI is an opt-in upgrade.
- Discipline required: no code path may present mock output as real (enforced by the `mode` field and tests).
- Agent quality with small local models will be limited; documented with benchmarks.

## Verification

- Provider contract test suite runs against `FakeProvider` in CI and against Ollama locally (`@pytest.mark.ollama`, opt-in).
- Tests assert `mode` is present and correct on every AI response type.
- Determinism test: identical inputs produce identical FakeProvider outputs.
- UI test: mock responses render the Demo/Mock badge.
