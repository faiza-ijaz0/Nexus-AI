# ADR-0006: Embedding model `bge-small-en-v1.5` (384 dimensions, English only)

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D4)
- **Related:** ADR-0005, ADR-0007, ADR-0012; PROJECT_PLAN.md §7.4, §9.2

## Context

RAG needs local, free embeddings that run on a CPU-only laptop (i5-8350U, 16 GB RAM) and fit free-tier databases (~0.5 GB). Embeddings must not require Ollama, which is optional.

## Decision

1. Default embedding model: **`BAAI/bge-small-en-v1.5`**, **384 dimensions**, run in-process on CPU via **`fastembed`** (ONNX Runtime; no PyTorch).
2. **Supported language: English only.** Non-English content can be ingested, but retrieval quality for it is unsupported and unevaluated. This is stated in the README, API docs and the knowledge-base UI.
3. Storage: `chunks.embedding vector(384)`; vectors L2-normalized; HNSW index with cosine distance. Each chunk records `embedding_model` and `embedding_dim`.
4. Queries may use the model's recommended retrieval instruction prefix; the choice is fixed per index version and evaluated.
5. Chunking respects the model's 512-token limit (target ≈ 300–400 tokens with overlap).
6. Lexical search uses PostgreSQL full-text search with the `english` configuration, fused with vector results via Reciprocal Rank Fusion.
7. Changing the model requires a new index version (new column/table), a background re-embedding job, and an evaluation comparison; dimensions are never mixed in one index.
8. Model download (prerequisite P6) happens only with approval; the cache directory is project-local and git-ignored. The model is not committed to the repository.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| `nomic-embed-text` (768d) via Ollama | Makes embeddings depend on optional Ollama; double storage per vector |
| Multilingual models | Larger/slower on CPU; multilingual quality would be unevaluated |
| Hosted embedding APIs | Paid or card-gated; violates $0 constraint |
| `sentence-transformers` + PyTorch | Much heavier install and memory footprint |

## Consequences

- Retrieval is **real** in every mode, including the public demo (subject to host memory; see ADR-0012).
- ~1.5 KB per vector (float32); storage budget must be tracked against free-tier limits; `halfvec` may be evaluated later.
- English-only limitation must be visible to users.

## Verification

- Golden-set retrieval evaluation (recall@k, MRR) gates CI from M7.
- Test asserts stored `embedding_dim = 384` and model name for every chunk.
- Documentation and UI contain the English-only notice (checked in M7 review).
