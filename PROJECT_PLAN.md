# NEXUS AI — Project Plan

> **Intelligent Data & AI Operations Platform**
> Document status: **Approved plan — nothing implemented yet.**
> Plan date: 2026-12-10 · Repository path: `C:\dev\nexus-ai` · License: MIT (public GitHub repository)

This document is the single source of truth for scope, architecture, roadmap and engineering rules.
Binding decisions are recorded as Architecture Decision Records in [`docs/adr/`](docs/adr/README.md).
Where this plan and an ADR disagree, the ADR wins and this plan must be corrected.

---

## Table of contents

1. [Product summary](#1-product-summary)
2. [Hard constraints](#2-hard-constraints)
3. [Approved decisions](#3-approved-decisions)
4. [Feature status model (honesty policy)](#4-feature-status-model-honesty-policy)
5. [Architecture](#5-architecture)
6. [Module catalogue](#6-module-catalogue)
7. [Data and database strategy](#7-data-and-database-strategy)
8. [Asynchronous processing](#8-asynchronous-processing)
9. [AI subsystem](#9-ai-subsystem)
10. [Data processing and ML](#10-data-processing-and-ml)
11. [Security requirements](#11-security-requirements)
12. [Observability](#12-observability)
13. [Repository structure](#13-repository-structure)
14. [Local development environment](#14-local-development-environment)
15. [Testing and verification strategy](#15-testing-and-verification-strategy)
16. [Continuous integration](#16-continuous-integration)
17. [Milestone roadmap](#17-milestone-roadmap)
18. [$0 deployment plan and free-tier limitations](#18-0-deployment-plan-and-free-tier-limitations)
19. [Risk register](#19-risk-register)
20. [Deferred decisions](#20-deferred-decisions)
21. [Change control](#21-change-control)

---

## 1. Product summary

NEXUS AI lets an organization:

- ingest **datasets** (CSV, XLSX, Parquet, JSON) and **documents** (PDF, Markdown, TXT, HTML);
- process and transform data through **versioned, allow-listed pipelines**;
- run **analytics** and **machine learning** (classification, regression, forecasting);
- query organizational knowledge through **RAG** with citations;
- orchestrate **controlled AI agents** with explicit tools, budgets and approvals;
- automate multi-step **workflows** with triggers;
- **observe and evaluate** AI behaviour (traces, retrieval and generation evals, regression gates);

all inside a **secure multi-tenant SaaS** architecture.

**Purpose:** credible engineering proof of work for Full-Stack, AI Engineer, AI Application Engineer and Backend/Platform roles.

**Non-goals (initially):** microservices, Kubernetes, multi-region, billing, SSO/SAML, non-English retrieval quality, arbitrary user code execution, GPU-dependent features.

---

## 2. Hard constraints

| # | Constraint |
|---|---|
| C1 | **$0 budget.** No mandatory paid API, paid service, subscription, credit card or hosted AI provider. Any service requiring a card on file is rejected. ([ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md)) |
| C2 | **Honesty.** No fake integrations. Every capability is labeled *Implemented*, *Demo/Mock*, *Optional real AI* or *Planned*. ([ADR-0014](docs/adr/0014-feature-status-labeling.md)) |
| C3 | **Modular monolith.** No premature microservices. ([ADR-0001](docs/adr/0001-modular-monolith.md)) |
| C4 | **Tenant isolation** enforced in the database (RLS + composite FKs) and proven by negative tests. ([ADR-0002](docs/adr/0002-multi-tenant-isolation.md)) |
| C5 | **No destructive downgrade migrations required.** Forward-only, expand/contract. ([ADR-0008](docs/adr/0008-forward-only-migrations-and-recovery.md)) |
| C6 | **Local environment isolation.** Never touch port 5433, the PulseDesk cluster, or any PulseDesk files, databases, services, environment variables or Git repositories. ([ADR-0013](docs/adr/0013-local-environment-isolation.md)) |
| C7 | **Windows-first local dev without Docker.** CI runs on Linux. |
| C8 | **Controlled changes.** Installs, downloads, database/role creation, migrations, Git operations, deployments and system-setting changes each require explicit user approval at the time they are needed. |

---

## 3. Approved decisions

| ID | Decision | ADR |
|---|---|---|
| — | Modular monolith with enforced module boundaries | [0001](docs/adr/0001-modular-monolith.md) |
| — | Shared-schema multi-tenancy with PostgreSQL RLS, composite FKs, negative cross-tenant tests | [0002](docs/adr/0002-multi-tenant-isolation.md) |
| D1 | PostgreSQL-backed durable job queue | [0003](docs/adr/0003-postgresql-job-queue.md) |
| D2 | Backend-owned authentication: HttpOnly session cookies + API keys | [0004](docs/adr/0004-backend-owned-authentication.md) |
| D3 | Existing PostgreSQL 17 on port 5432; pgvector to be built with VS 2022 Build Tools (not yet installed) | [0005](docs/adr/0005-postgresql-17-and-pgvector.md) |
| D4 | Embeddings: `bge-small-en-v1.5`, 384 dims; English is the only supported language initially | [0006](docs/adr/0006-embedding-model.md) |
| D5 | Deterministic `FakeProvider` is the public demo default (labeled Demo/Mock); Ollama optional locally; hosted inference never required | [0007](docs/adr/0007-ai-provider-abstraction-and-demo-mode.md) |
| — | Forward-only migrations, expand/contract, documented recovery | [0008](docs/adr/0008-forward-only-migrations-and-recovery.md) |
| D6 | Repository at `C:\dev\nexus-ai`; uv + pnpm monorepo | [0009](docs/adr/0009-repository-layout-and-tooling.md) |
| D7 | Python `>=3.12,<3.14`, local development on installed 3.13; Node 24 LTS | [0010](docs/adr/0010-runtime-versions.md) |
| D8 | Public GitHub repository, MIT License | [0011](docs/adr/0011-public-repository-and-mit-license.md) |
| — | $0 deployment strategy | [0012](docs/adr/0012-zero-budget-deployment-strategy.md) |
| — | Local environment isolation (PulseDesk exclusion) | [0013](docs/adr/0013-local-environment-isolation.md) |
| — | Feature status labeling | [0014](docs/adr/0014-feature-status-labeling.md) |

---

## 4. Feature status model (honesty policy)

Every user-visible capability carries exactly one status, shown in docs, API responses and UI ([ADR-0014](docs/adr/0014-feature-status-labeling.md)).

| Status | Meaning | Example |
|---|---|---|
| **Implemented** | Real, functional, tested code path. | Dataset upload and profiling |
| **Demo/Mock** | Deterministic stand-in, clearly labeled in UI and API (`"mode": "mock"`). | FakeProvider-generated answer text |
| **Optional real AI** | Real model inference, available only when the operator configures a local Ollama (or another optional, user-supplied OpenAI-compatible endpoint). Never required. | Ollama-generated RAG answer |
| **Planned** | Not built. Must never be presented as working. | Everything, as of this document |

### Current status matrix

| Capability | Status today | Target status | Milestone |
|---|---|---|---|
| Auth, orgs, RBAC, API keys | Planned | Implemented | M2 |
| Durable jobs | Planned | Implemented | M4 |
| Dataset ingestion, profiling, versioning | Planned | Implemented | M5 |
| Pipelines (allow-listed transforms) | Planned | Implemented | M5 |
| LLM generation | Planned | Demo/Mock (default) + Optional real AI (Ollama) | M6 |
| Embeddings + retrieval | Planned | Implemented (local `bge-small-en-v1.5`) | M7 |
| RAG answer generation | Planned | Demo/Mock (extractive, cited) + Optional real AI | M7 |
| Evaluation harness | Planned | Implemented (retrieval metrics); LLM-judge = Optional real AI | M8 |
| Analytics and ML training/prediction/forecasting | Planned | Implemented | M9 |
| Agents | Planned | Implemented orchestration/policy; reasoning = Demo/Mock (scripted) or Optional real AI | M10 |
| Workflow automation | Planned | Implemented | M11 |
| Public demo | Planned | Implemented, AI in Demo/Mock mode | M13 |

At runtime, AI responses carry `generation.mode` (`"real"` | `"mock"`), the UI shows a **Demo/Mock** badge on mock output, and a capabilities endpoint (e.g. `GET /api/v1/capabilities`) reports which providers and features are active in the running environment.

Note: retrieval, data pipelines and ML are **real** in every mode (subject to the free-host memory fallback described in §18); only LLM text generation and LLM-driven reasoning are mocked by default.

---

## 5. Architecture

### 5.1 Style

A **modular monolith** ([ADR-0001](docs/adr/0001-modular-monolith.md)): one Python package (`nexus`) deployed as two process types — **API** (FastAPI) and **worker** — plus a **Next.js** web frontend. Modules are internally layered and communicate only through public application interfaces. Boundaries are enforced in CI with `import-linter`, so a module can be extracted into a service later if justified by evidence.

### 5.2 Runtime view

```mermaid
flowchart LR
  B[Browser] -->|HTTPS, same-origin /api/*| W[Next.js web]
  W -->|rewrite/proxy /api/*| A[FastAPI API]
  C[API clients] -->|API key| A
  A --> P[(PostgreSQL 17 + pgvector)]
  K[Worker process] --> P
  A -.optional.-> R[(Redis / Memurai)]
  K -.optional.-> R
  A --> S[(Blob storage)]
  K --> S
  K -.optional.-> O[Ollama local LLM]
  A -.optional.-> O
  K --> E[fastembed: bge-small-en-v1.5 local ONNX]
  A --> E
```

- **PostgreSQL** is the system of record for business data, vectors **and** the job queue.
- **Redis** (Memurai locally) is used for rate limiting, caching and progress fan-out. It is **never** the source of truth; when absent, the platform degrades to Postgres-based fallbacks ([ADR-0003](docs/adr/0003-postgresql-job-queue.md)).
- **Blob storage** sits behind an interface: local filesystem in dev; S3-compatible or Postgres-backed small-blob storage in the free deployment ([ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md)).
- **Embeddings** run in-process via `fastembed` (ONNX, CPU). **LLM generation** goes through the provider abstraction ([ADR-0007](docs/adr/0007-ai-provider-abstraction-and-demo-mode.md)).

### 5.3 Module internal layering

```
nexus/<module>/
  domain/          # entities, value objects, pure rules — no I/O, no framework imports
  application/     # use cases/services, ports (Protocols), DTOs — the module's public API
  infrastructure/  # SQLAlchemy repositories, adapters, job handlers
  api/             # FastAPI routers + Pydantic request/response schemas
```

Rules (enforced by `import-linter`):

1. `domain` imports nothing from other layers or other modules except `nexus.core.domain`.
2. A module may import another module **only** via `nexus.<other>.application` (public interface).
3. No module reads or writes another module's tables.
4. `api` layers never import `infrastructure` of other modules.
5. No import cycles between modules.

### 5.4 Module dependency direction

```
core ◀── identity ◀── (all business modules)
core ◀── storage, jobs, observability   (infrastructure services used by business modules)
ai ◀── knowledge, evaluation, agents
datasets ◀── pipelines, analytics, ml
agents ──▶ knowledge, datasets, analytics, ml   (through tool adapters over public interfaces)
workflows ──▶ pipelines, ml, knowledge, agents  (orchestrates via jobs)
```

### 5.5 Cross-cutting concerns

| Concern | Approach |
|---|---|
| Configuration | `pydantic-settings`, typed, validated at startup, `.env` locally (`.env` never committed; `.env.example` committed) |
| Errors | Typed domain errors → RFC 9457 `application/problem+json` responses; no stack traces to clients |
| IDs | UUIDv7 generated in application code (PG17 has no native `uuidv7()`) |
| Time | UTC everywhere (`timestamptz`) |
| Request context | `request_id`, `org_id`, `user_id`, `trace_id` propagated via context vars into logs, traces and jobs |
| API contract | FastAPI OpenAPI → generated TypeScript client; CI fails on drift |
| Pagination | Cursor-based (keyset) for list endpoints |
| Idempotency | `Idempotency-Key` header on non-idempotent create endpoints; job idempotency keys |

---

## 6. Module catalogue

| Module | Responsibility | Initial tables (indicative) | Depends on |
|---|---|---|---|
| `core` | Config, DB engine/sessions, tenant context, errors, logging setup, IDs, security primitives (hashing, token generation) | — | — |
| `identity` | Users, organizations, memberships, roles/RBAC, sessions, API keys, audit log | `users`, `organizations`, `memberships`, `sessions`, `api_keys`, `audit_events` | core |
| `storage` | Blob put/get/delete behind an interface, sha256 content addressing, size/type validation | `blobs` | core, identity |
| `jobs` | Durable queue, worker runtime, leases, retries, idempotency, dead letters, scheduling, progress events | `jobs`, `job_attempts`, `schedules`, `schedule_fires` | core |
| `datasets` | Upload, parsing, schema inference, profiling, immutable versions, lineage | `datasets`, `dataset_versions`, `dataset_columns`, `dataset_profiles` | core, identity, storage, jobs |
| `pipelines` | Versioned DAG definitions of allow-listed transform steps, runs, step results, lineage | `pipelines`, `pipeline_versions`, `pipeline_runs`, `pipeline_step_runs` | datasets, jobs |
| `analytics` | Descriptive statistics, aggregations, correlation, time-series summaries over dataset versions | `analysis_runs` | datasets, jobs |
| `ml` | Training jobs (scikit-learn), model registry, hash-verified artifacts, batch predictions, forecasting (statsmodels), model cards | `ml_models`, `model_versions`, `training_runs`, `prediction_runs`, `forecast_runs` | datasets, storage, jobs |
| `ai` | Provider ports (`ChatModel`, `EmbeddingModel`), adapters (Fake, Ollama, OpenAI-compatible), structured outputs, tool-call contract, prompt registry, LLM call tracing | `prompt_templates`, `prompt_versions`, `llm_calls` | core, identity |
| `knowledge` | Knowledge bases, document ingestion, parsing, chunking, embedding, hybrid retrieval, cited answers | `knowledge_bases`, `documents`, `document_versions`, `chunks` | ai, storage, jobs |
| `agents` | Agent definitions, tool registry, policy engine (scopes, budgets, approvals), run loop, persisted step traces | `agent_definitions`, `agent_runs`, `agent_steps`, `tool_approvals` | ai, knowledge, datasets, analytics, ml, jobs |
| `workflows` | Triggers (manual, schedule, event, webhook), versioned multi-step workflows, run history | `workflows`, `workflow_versions`, `workflow_runs`, `workflow_step_runs`, `triggers` | pipelines, ml, knowledge, agents, jobs |
| `evaluation` | Golden datasets, eval runs, retrieval metrics, deterministic generation checks, optional LLM-judge, regression gates | `eval_datasets`, `eval_cases`, `eval_runs`, `eval_results` | ai, knowledge |
| `observability` | Logging config, OpenTelemetry tracing, Prometheus metrics (low-level infrastructure used by all business modules). Domain trace views are served by their owning modules (`ai`: LLM calls, `agents`: steps, `jobs`: attempts, `pipelines`: step runs) to avoid an import cycle | — | core |

Every tenant-owned table above carries `org_id` and follows [§7.2](#72-tenant-isolation).

---

## 7. Data and database strategy

### 7.1 Engine and access

- **PostgreSQL 17** (local: existing Windows service on `127.0.0.1:5432`; CI: `pgvector/pgvector:pg17` container) ([ADR-0005](docs/adr/0005-postgresql-17-and-pgvector.md)).
- **pgvector** extension required from M7 (vector columns). Not installed locally yet.
- **SQLAlchemy 2.0 (async)** + **psycopg 3**; **Alembic** migrations.
- Local database names: `nexus_dev` (development) and `nexus_test_<random>` (disposable, test-only). Exact names finalized in M1.

### 7.2 Tenant isolation

Defined in [ADR-0002](docs/adr/0002-multi-tenant-isolation.md). Summary:

- Shared schema; every tenant-owned row has `org_id uuid NOT NULL`.
- **RLS** `ENABLE` + `FORCE` on every tenant-owned table; policies compare `org_id` with `current_setting('app.current_org_id', true)::uuid`. A missing setting yields no rows (**fail closed**).
- Tenant context is set per transaction with `set_config('app.current_org_id', …, true)` (transaction-local, pooler-safe).
- **Database roles:**
  - `nexus_owner` — owns schema objects, runs migrations; never used by the running application.
  - `nexus_app` — API runtime; `NOSUPERUSER NOBYPASSRLS`; subject to RLS.
  - `nexus_worker` — worker runtime; `NOBYPASSRLS`; one extra narrowly scoped policy allowing it to claim rows in `jobs` across tenants; job handlers then execute under the job's tenant context.
  - The `postgres` superuser is used only by the user, once, to bootstrap roles and the database (M1, with approval).
- **Composite foreign keys:** each tenant table has `UNIQUE (org_id, id)`; children reference `(org_id, parent_id)` so cross-tenant references are impossible even if application code is wrong.
- **Global tables** (`users`, `sessions`) are not tenant-scoped; access is governed by user-context policies and application checks, documented in ADR-0002.
- **API semantics:** cross-tenant access returns `404` (no existence disclosure).
- **Negative tests** (see [§15.4](#154-tenant-isolation-test-suite)) plus a schema-introspection test failing CI if any table with `org_id` lacks RLS, FORCE RLS or a policy.

### 7.3 Data integrity

- Dataset versions, document versions and model artifacts are **immutable** and **content-addressed** (sha256).
- Mutable aggregates use optimistic concurrency (`version` column; conflict → `409`).
- Constraints in the database (NOT NULL, CHECK, UNIQUE, FK), not only in application code.
- `created_at` / `updated_at` on all tables; soft-delete only where business-relevant, otherwise hard delete with audit event.

### 7.4 Vectors and search

- `chunks.embedding vector(384)` with `embedding_model` and `embedding_dim` recorded per row ([ADR-0006](docs/adr/0006-embedding-model.md)).
- HNSW index, cosine distance on normalized vectors.
- `chunks.tsv tsvector` with the `english` text-search configuration for lexical retrieval.
- Hybrid retrieval: vector top-k + full-text top-k fused with **Reciprocal Rank Fusion**, always filtered by tenant (RLS) and knowledge base.
- Changing embedding model = new column/table + background re-embed job; never mixing dimensions in one index.

### 7.5 Migrations

Defined in [ADR-0008](docs/adr/0008-forward-only-migrations-and-recovery.md). Summary:

- **Forward-only.** Downgrade migrations are **not required** and are never run against shared or production data. A `downgrade()` may exist only when it is non-destructive; otherwise it raises with a pointer to the recovery runbook.
- **Expand → migrate → contract** for breaking schema changes, across separate releases.
- `CREATE INDEX CONCURRENTLY` (outside transactions) for large tables; `lock_timeout` / `statement_timeout` set in migrations.
- Before any migration on a non-disposable database: logical backup (`pg_dump`) and recorded revision.
- Recovery order: (1) roll-forward fix migration, (2) restore from backup, (3) provider restore features where available on the free tier (verify at M13).
- CI: upgrade empty → head; upgrade previous-release snapshot → head with seed data; model/migration drift check (`alembic check`); migration linting for dangerous operations (tool chosen in M1, open-source only).

---

## 8. Asynchronous processing

Defined in [ADR-0003](docs/adr/0003-postgresql-job-queue.md).

- **Queue storage:** `jobs` table in PostgreSQL. Enqueue happens **in the same transaction** as the business write (transactional outbox semantics) — no "committed data but lost job" or "job without data".
- **Claiming:** `FOR UPDATE SKIP LOCKED` batch claim, ordered by priority and `run_at`.
- **Leases:** `lease_owner`, `lease_expires_at`; heartbeats extend the lease; a reaper re-queues expired leases (crashed workers).
- **Delivery semantics:** **at-least-once**. Every handler must be idempotent (deterministic output IDs, upserts keyed on natural keys, "already done" checks).
- **Idempotent enqueue:** `UNIQUE (org_id, kind, idempotency_key)`.
- **Retries:** exponential backoff with full jitter, capped; per-kind `max_attempts`; error classification (retryable vs permanent). Exhausted → `dead` status (dead-letter), visible in UI and re-drivable manually.
- **Cancellation:** cooperative (handlers check a cancel flag between steps).
- **Scheduling:** `schedules` + `schedule_fires` with `UNIQUE (schedule_id, fire_at)` so a cron fire is enqueued exactly once even with several schedulers.
- **Wake-up:** `LISTEN/NOTIFY` for low latency (direct, non-pooled connection) with polling fallback.
- **Progress:** stored on the job row; streamed to the UI via Server-Sent Events; Redis pub/sub used for fan-out when available, Postgres polling otherwise.
- **Deployment modes:** separate worker process (local, CI) or **embedded worker** inside the API process (free-tier hosts without background workers).
- **Windows compatibility:** worker is asyncio-based; no `fork` dependency.

---

## 9. AI subsystem

### 9.1 Provider abstraction ([ADR-0007](docs/adr/0007-ai-provider-abstraction-and-demo-mode.md))

| Adapter | Purpose | Required? | Status label |
|---|---|---|---|
| `FakeProvider` | Deterministic, offline, used in all tests and as **public demo default** | Always available | Demo/Mock |
| `OllamaProvider` | Real local inference (CPU on the dev machine) | Optional | Optional real AI |
| `OpenAICompatibleProvider` | Optional operator-supplied endpoint (LM Studio, llama.cpp server, any OpenAI-compatible API the operator chooses) | Optional, never required, never configured by default | Optional real AI |

- Ports: `ChatModel.generate / stream / generate_structured / generate_with_tools`, `EmbeddingModel.embed_documents / embed_query`.
- Every AI response includes `generation: { provider, model, mode: "real" | "mock" }`; the UI renders a visible **Demo/Mock** badge when `mode = "mock"`.
- **Structured outputs:** Pydantic model → JSON Schema → provider (Ollama `format` when available) → validate → at most one repair retry → typed error.
- **Tool calling contract:** tools declared with typed Pydantic input/output schemas; the model proposes, the application validates and executes.
- **Prompt registry:** versioned prompt templates; every LLM call records prompt version, provider, model, latency, token counts (when reported), and outcome in `llm_calls`.
- **FakeProvider behaviour:** deterministic from inputs; RAG answers are **extractive** (built from retrieved chunks, with real citations) and prefixed/labeled as Demo/Mock; structured outputs come from registered schema-valid fixtures; agent reasoning follows scripted, deterministic plans.

### 9.2 RAG ([ADR-0006](docs/adr/0006-embedding-model.md))

- Ingestion (job): parse → normalize → chunk (token-aware, target ≈ 300–400 tokens with overlap; model max 512) → embed with `bge-small-en-v1.5` → store chunks with provenance (document version, page/section, offsets).
- Retrieval: hybrid vector + full-text with RRF, tenant- and knowledge-base-scoped.
- Answering: grounded prompt with retrieved context; answers must cite chunk IDs; uncited claims flagged by deterministic checks.
- **Language:** English is the only supported language. Non-English documents may be ingested but retrieval quality is unsupported and unevaluated; the UI and docs say so.
- **Prompt-injection posture:** retrieved content is treated as untrusted data, delimited in prompts, and can never grant tool permissions.

### 9.3 Agents

- Explicit **tool registry** over public module interfaces (e.g. `search_knowledge`, `describe_dataset`, `run_analysis`, `run_forecast`).
- **Policy engine:** per-tool scopes checked against the caller's RBAC, step budget, wall-clock timeout, token budget, and **human approval** for any side-effecting tool.
- No arbitrary code execution, shell, or network tools.
- Every step (proposal, validation result, tool input/output, approval) persisted in `agent_steps`.
- Small local models are weak at tool calling: plans are constrained to schema-validated JSON; invalid proposals are rejected, not "fixed up" silently.

### 9.4 Evaluation

- Golden datasets versioned in `evals/` (repository) and importable into `eval_datasets` (database).
- **Deterministic metrics (gate CI):** retrieval recall@k, MRR, citation presence/validity, schema validity, refusal-when-no-context.
- **LLM-judge metrics (Optional real AI):** faithfulness/relevance via local Ollama; reported, not gating, because small-model judges are noisy.
- Regression gate: CI fails if deterministic metrics drop below recorded baselines.

---

## 10. Data processing and ML

- **Parsing/transforms:** pandas (with pyarrow for Parquet). File size and row limits enforced per environment.
- **Pipelines:** typed JSON DAG definitions; each step is an allow-listed transform with a validated parameter schema (select/rename/cast/filter/derive-by-expression-whitelist/join/aggregate/deduplicate/impute). No `eval`, no user Python.
- **Lineage:** each pipeline run records input dataset versions → output dataset version.
- **ML:** scikit-learn `Pipeline`s (preprocessing + estimator), train/validation split with fixed seeds, metrics persisted, model cards generated.
- **Forecasting:** statsmodels (exponential smoothing, SARIMAX) with backtesting; baseline (naive/seasonal-naive) always reported for comparison.
- **Artifacts:** serialized with joblib, stored as blobs, **sha256-verified before loading**, and only artifacts produced by the platform's own training jobs are ever loaded (no user-uploaded pickles).
- **Resource limits:** training jobs have row/feature/time caps, stricter in the free deployment.

---

## 11. Security requirements

| Area | Requirement |
|---|---|
| Authentication ([ADR-0004](docs/adr/0004-backend-owned-authentication.md)) | Argon2id password hashing; opaque 256-bit session tokens stored **hashed** server-side; `HttpOnly`, `Secure` (except plain-HTTP localhost), `SameSite=Lax` cookies (`__Host-` prefix when deployed); idle and absolute expiry; rotation on login and privilege change; logout revokes server-side |
| Same-origin browser access | The browser talks only to the web origin; `/api/*` is proxied to the API so session cookies stay first-party |
| CSRF | SameSite cookies + Origin/`Sec-Fetch-Site` verification on state-changing requests |
| API keys | Prefix + secret; only a hash stored; org-bound, scoped, expirable, revocable, `last_used_at` tracked; shown once at creation |
| Authorization | RBAC (owner, admin, member, viewer) checked in application services; RLS as a second, independent layer |
| Tenant isolation | [ADR-0002](docs/adr/0002-multi-tenant-isolation.md) + negative test suite |
| Rate limiting | Login, registration, API key and AI endpoints; Redis-backed when available, Postgres fallback otherwise |
| Input handling | Pydantic validation on all inputs; upload size limits, MIME sniffing, extension allow-list, parser timeouts, zip-bomb/decompression limits |
| Secrets | Never committed; `.env.example` only; secret scanning in CI (gitleaks) |
| Dependencies | `pip-audit`, `pnpm audit`, Dependabot, CodeQL (free for public repositories) |
| HTTP | Security headers (CSP, HSTS in deployed env, `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors`), strict CORS allow-list |
| AI-specific | Retrieved and uploaded content is untrusted; tool permissions never derived from model output; approvals for side effects; output schema validation; per-org AI quotas |
| Artifacts | Only hash-verified, platform-produced model artifacts are deserialized |
| Audit | Security-relevant events (login, key creation, role change, data deletion, approvals) written to `audit_events` |
| Logging | No passwords, tokens, API keys or document contents in logs; PII-aware redaction |
| Threat model | STRIDE-style threat model document produced in M12, updated when new surfaces are added |

Email delivery (verification, password reset) needs an email service; none is assumed. Initially: no email flows; development-only reset via CLI. Any later email integration must be free and optional (**Planned**).

---

## 12. Observability

- **Logs:** `structlog` JSON logs with `request_id`, `trace_id`, `org_id`, `user_id`, `job_id`.
- **Traces:** OpenTelemetry SDK, instrumenting FastAPI, SQLAlchemy and outbound HTTP; console/OTLP exporter configurable. No paid backend required; an optional free tracing backend may be evaluated later.
- **Metrics:** Prometheus-format `/metrics` (request latency, job queue depth/age, job failures, LLM latency, retrieval latency).
- **Domain traces in the database:** `llm_calls`, `agent_steps`, `job_attempts`, `pipeline_step_runs` — each exposed through its owning module's API and viewable in the UI per tenant.
- **Health:** `/health/live` (process) and `/health/ready` (DB reachable, migrations at head, optional dependencies reported as degraded rather than failing).

---

## 13. Repository structure

```
nexus-ai/
├─ apps/
│  ├─ web/                      # Next.js (App Router), TypeScript, Tailwind, shadcn/ui
│  └─ api/                      # Thin entrypoints: ASGI app factory + worker CLI
├─ packages/
│  ├─ nexus/                    # Python package (uv workspace member)
│  │  ├─ src/nexus/
│  │  │  ├─ core/  identity/  storage/  jobs/  datasets/  pipelines/
│  │  │  ├─ analytics/  ml/  ai/  knowledge/  agents/  workflows/
│  │  │  └─ evaluation/  observability/
│  │  ├─ migrations/            # Alembic
│  │  └─ tests/
│  │     ├─ unit/  integration/  contract/  tenancy/  evals/
│  └─ api-client/               # Generated TypeScript client (from OpenAPI)
├─ evals/                       # Versioned golden datasets and eval configs
├─ data/samples/                # Small, redistributable sample datasets/documents (licenses recorded)
├─ scripts/                     # Cross-platform Python scripts (env check, db bootstrap, seed, openapi export)
├─ docs/
│  ├─ adr/                      # Architecture Decision Records
│  ├─ architecture/             # Diagrams, data model, module map
│  └─ runbooks/                 # Local setup, migrations & recovery, deployment
├─ .github/workflows/           # CI
├─ pyproject.toml               # uv workspace root + tool config (ruff, mypy, pytest, import-linter)
├─ package.json                 # Root scripts; pnpm workspace
├─ pnpm-workspace.yaml
├─ .gitattributes  .editorconfig  .gitignore  .env.example
├─ LICENSE                      # MIT
├─ README.md
└─ PROJECT_PLAN.md
```

As of M0: repository tooling, CI, docs, the `nexus` package skeleton (module docstrings only), `scripts/` and `tests/repo/`. `apps/web`, `apps/api` and `packages/api-client` are created by M1/M3. Layer subpackages inside each module are created when a module first receives code.

---

## 14. Local development environment

### 14.1 Verified machine facts (inspection on 2026-12-10)

| Item | Value |
|---|---|
| OS / shell | Windows 11 Pro; PowerShell 5.1; Git Bash available |
| Hardware | Intel i5-8350U (4C/8T), 15.9 GB RAM, Intel UHD 620, **no discrete GPU** |
| Python | 3.13.14 (only interpreter); `uv` 0.12.18 installed but not on PATH (`python -m uv` works) |
| Node | Node 24.18.0, npm 11.16.0, pnpm 11.21.0 (yarn shim broken — not used) |
| Git | 2.46.2; global `core.autocrlf` unset → repository `.gitattributes` will normalize line endings |
| PostgreSQL | 17.11 Windows service `postgresql-x64-17`, `127.0.0.1:5432`; `bin\` not on PATH; **pgvector not installed** |
| Excluded | Port **5433** = PulseDesk embedded cluster — **never touched** ([ADR-0013](docs/adr/0013-local-environment-isolation.md)) |
| Redis | Memurai 4.1.2 (Redis 7.2 API) service on `127.0.0.1:6379` (Developer edition — development use) |
| C++ toolchain | None (needed to build pgvector) |
| Ollama / Docker | Not installed |

### 14.2 Local topology (no Docker)

| Process | How it runs |
|---|---|
| PostgreSQL | Existing service on 5432; database `nexus_dev`; roles per §7.2 |
| Redis | Existing Memurai on 6379 (optional) |
| API | `uv run` uvicorn with reload |
| Worker | `uv run` worker CLI (separate process) |
| Web | `pnpm --filter web dev` |
| Embeddings | `fastembed` in-process; model cached in a git-ignored directory |
| LLM | `FakeProvider` by default; Ollama if installed and configured |

Configuration always names host and port explicitly (`127.0.0.1:5432`); there is no reliance on PG defaults or `PG*` environment variables ([ADR-0013](docs/adr/0013-local-environment-isolation.md)).

### 14.3 Prerequisites and when they are needed

Each item requires explicit approval when its milestone starts.

| # | Prerequisite | Needed by |
|---|---|---|
| P1 | Git repository initialization in `C:\dev\nexus-ai` | M0 |
| P2 | Install Python and Node dev dependencies into the project (uv venv, pnpm `node_modules`) — project-local only | M0 |
| P3 | Public GitHub repository created by the user | M0 (for CI) |
| P4 | User runs one bootstrap step as `postgres` superuser to create `nexus_owner`, `nexus_app`, `nexus_worker` and `nexus_dev` | M1 |
| P5 | Visual Studio 2022 Build Tools (C++ workload) installed, pgvector built and installed into PG17 (admin rights) | M7 (recommended earlier to de-risk) |
| P6 | Download `bge-small-en-v1.5` ONNX model via fastembed (project cache) | M7 |
| P7 | Optional: Ollama for Windows + one small chat model (≈1.5–3B, Q4) | M6 (optional) |
| P8 | ~~Decide how `uv` is invoked~~ — **decided at M0: `python -m uv` everywhere; PATH unchanged** | M0 |

`UV_PYTHON_DOWNLOADS=never` will be used locally so uv never downloads interpreters implicitly.

### 14.4 Expected local AI performance

Estimates to be replaced by a measured benchmark in M6: a 3B-parameter Q4 model ≈ 4–8 tokens/s and a 7–8B model ≈ 1.5–3 tokens/s on this CPU. Embedding `bge-small-en-v1.5` on CPU is fast enough for demo-scale corpora (benchmark in M7).

---

## 15. Testing and verification strategy

### 15.1 Tooling

| Layer | Tools |
|---|---|
| Python quality | `ruff` (lint + format), `mypy --strict`, `import-linter` |
| Python tests | `pytest`, `pytest-asyncio`, `httpx` ASGI client, `hypothesis` |
| TypeScript quality | `tsc --noEmit`, ESLint, Prettier |
| TS tests | Vitest + Testing Library; Playwright end-to-end |
| Contract | OpenAPI export → regenerate client → fail on diff |
| Security | `pip-audit`, `pnpm audit`, gitleaks, CodeQL |
| Load (M12) | Locust (Python) |

### 15.2 Test tiers

| Tier | Scope | Runs |
|---|---|---|
| Unit | Domain logic, pure functions | Always (local + CI) |
| Integration | Repositories, API endpoints, jobs against real PostgreSQL | Always |
| Tenancy | Negative cross-tenant suite (§15.4) | Always, gating |
| Contract | OpenAPI ↔ client; provider adapters against `FakeProvider` contract | Always |
| Retrieval evals | Real `bge-small-en-v1.5` embeddings on golden set | CI (model cached) and local after P6 |
| Real AI | `@pytest.mark.ollama` tests against local Ollama | Opt-in, local only, never gating CI |
| End-to-end | Playwright on core user journeys | CI from M3 |

### 15.3 Database tests without Docker

- The test harness creates a disposable `nexus_test_<random>` database on `127.0.0.1:5432`, runs migrations to head, and drops it afterwards. Creating test databases needs `CREATEDB`, granted locally to `nexus_owner` only (runtime roles never get it).
- The harness **refuses** to create or drop any database whose name does not start with `nexus_test_`, and refuses any port other than the configured NEXUS port (never 5433) ([ADR-0013](docs/adr/0013-local-environment-isolation.md)).
- Per-test isolation via transaction rollback; RLS tests switch to `nexus_app` / `nexus_worker` with `SET ROLE` to exercise real policies.
- CI uses the `pgvector/pgvector:pg17` service container with the same harness.

### 15.4 Tenant isolation test suite

For **every** tenant-owned table (discovered by schema introspection, so new tables are covered automatically):

1. Data created in org A is invisible from org B context (`SELECT` returns 0 rows).
2. `UPDATE`/`DELETE` from org B context affect 0 rows.
3. `INSERT` with org A's `org_id` from org B context is rejected.
4. Composite FK prevents a child in org B referencing a parent in org A.
5. With no tenant context set, no rows are visible (fail closed).
6. Introspection: every table with `org_id` has RLS enabled, FORCE RLS, and at least one policy.

At the API level: for every resource endpoint, an org B user requesting an org A resource ID receives `404`; list endpoints never leak org A rows; API keys of org A cannot access org B.

### 15.5 Reliability tests (jobs)

Worker killed mid-job → lease expiry → job re-run exactly to completion without duplicate effects; duplicate enqueue with same idempotency key → one job; retry backoff schedule; dead-letter after `max_attempts`; schedule fires once with two schedulers running.

### 15.6 Definition of done (every milestone)

- All checks pass locally (`pnpm verify`) and in CI.
- Failure paths tested, not just happy paths.
- New tenant tables covered by the isolation suite.
- ADR written or updated for any significant decision.
- Feature status matrix (§4) updated; no unlabeled mock behaviour.
- Docs/runbooks updated.

---

## 16. Continuous integration

GitHub Actions (free for public repositories), Linux runners:

1. **Python:** setup (Python 3.12 and 3.13 matrix) → `uv sync --frozen` → ruff → mypy → import-linter → pytest (with Postgres + Redis service containers).
2. **Migrations:** empty → head; previous-release snapshot → head; `alembic check`; migration lint.
3. **Web:** pnpm install (frozen lockfile) → lint → typecheck → Vitest → build.
4. **Contract:** export OpenAPI → regenerate client → `git diff --exit-code`.
5. **Evals:** retrieval golden-set evaluation with baseline gate (from M7).
6. **E2E:** Playwright against API + web started in CI (from M3).
7. **Security:** gitleaks, pip-audit, pnpm audit, CodeQL, Dependabot.

Lockfiles (`uv.lock`, `pnpm-lock.yaml`) are committed for reproducibility.

---

## 17. Milestone roadmap

Each milestone starts only after explicit approval and ends with the verification criteria met.

### M0 — Repository foundation
- **Deliverables:** Git init (P1), monorepo skeleton per §13, uv workspace + pnpm workspace, tool configs (ruff, mypy, pytest, import-linter, ESLint, Prettier), `.gitattributes` (LF normalization), `.editorconfig`, `.gitignore`, `.env.example`, `LICENSE` (MIT), `README.md`, root `pnpm verify`, CI workflow skeleton, ADR index. TypeScript type-checking, Vitest and Playwright are configured with the first TypeScript workspace package in M3 (no TS sources exist in M0).
- **Depends on:** this plan; P1, P2, P3, P8.
- **Verify:** `pnpm verify` passes locally on Windows and in CI on Linux; an intentional import-boundary violation fails import-linter; secret scan runs.

### M1 — Core backend platform
- **Deliverables:** settings, async DB layer, Alembic setup, UUIDv7, error model (problem+json), request context, structured logging, health/readiness, test database harness with safety guards, DB bootstrap script (roles + `nexus_dev`) executed by the user (P4), migrations & recovery runbook.
- **Depends on:** M0, P4.
- **Verify:** migrations upgrade from empty to head; `alembic check` clean; harness refuses non-`nexus_test_` names and port 5433; readiness reports DB state; no downgrade required.

### M2 — Identity and tenancy
- **Deliverables:** users, orgs, memberships, RBAC, sessions (HttpOnly cookies), API keys, audit log, RLS policies, composite FKs, `nexus_app`/`nexus_worker` grants, rate limiting on auth.
- **Depends on:** M1.
- **Verify:** full tenant isolation suite (§15.4) green; auth security tests (session fixation, expiry, revocation, CSRF origin checks, API key scope); RLS introspection test green.

### M3 — Web application shell
- **Deliverables:** Next.js app, `/api/*` proxy to backend, login/registration, org switcher, app layout, generated typed client, feature status badges component.
- **Depends on:** M2.
- **Verify:** Playwright: register → login → switch org → logout; cookies first-party and HttpOnly; contract drift check in CI.

### M4 — Jobs and storage
- **Deliverables:** Postgres job queue, worker CLI, embedded-worker mode, leases/heartbeats/reaper, retries with jitter, idempotent enqueue, dead letters + re-drive, schedules, SSE progress, blob storage interface (local FS adapter), job UI.
- **Depends on:** M1, M2.
- **Verify:** reliability tests (§15.5); jobs run under correct tenant context; no cross-tenant job visibility via API.

### M5 — Datasets and pipelines
- **Deliverables:** upload (CSV/XLSX/Parquet/JSON) with validation, schema inference, profiling, immutable versions, allow-listed transforms, pipeline DAG definitions and runs, lineage, UI.
- **Depends on:** M2, M4.
- **Verify:** golden-file tests per format and transform; malformed/oversized files rejected cleanly; failure at step N leaves consistent state and is retryable; lineage queries correct.

### M6 — AI provider layer
- **Deliverables:** `ChatModel`/`EmbeddingModel` ports, `FakeProvider`, `OllamaProvider`, `OpenAICompatibleProvider` (optional), structured outputs with repair retry, tool-call contract, prompt registry, `llm_calls` tracing, `mode` labeling in responses, CPU benchmark script.
- **Depends on:** M1, M2. Optional P7.
- **Verify:** provider contract tests against Fake (CI); opt-in Ollama tests pass locally if installed; every AI response carries `mode`; benchmark results recorded in docs.

### M7 — Knowledge and RAG
- **Deliverables:** pgvector migration, knowledge bases, document ingestion jobs (PDF/MD/TXT/HTML), chunking, `bge-small-en-v1.5` embeddings, HNSW + full-text indexes, hybrid retrieval with RRF, cited answers (Demo/Mock extractive by default, Optional real AI via Ollama), English-only notice, UI.
- **Depends on:** M4, M6, P5, P6.
- **Verify:** retrieval recall@k and MRR above baseline on golden set in CI; every answer cites tenant-scoped chunks; prompt-injection fixtures in documents do not alter system behaviour; re-ingestion is idempotent.

### M8 — Evaluation and observability
- **Deliverables:** eval datasets/runs/results, deterministic metrics, optional LLM-judge, CI regression gate, OpenTelemetry tracing, Prometheus metrics, trace explorer UI (LLM calls, jobs).
- **Depends on:** M6, M7.
- **Verify:** an intentionally degraded retriever fails the CI gate; traces correlate request → job → LLM call; metrics endpoint exposes queue depth and latency.

### M9 — Analytics and ML
- **Deliverables:** analytics runs, scikit-learn training jobs, model registry and cards, hash-verified artifacts, batch predictions, forecasting with backtests and baselines, UI.
- **Depends on:** M4, M5.
- **Verify:** seeded training reproduces identical metrics; reference datasets meet documented metric thresholds; tampered artifact hash → load refused.

### M10 — Agents
- **Deliverables:** agent definitions, tool registry over public module interfaces, policy engine (scopes, step/token/time budgets, approvals), run loop, persisted traces, approval UI; scripted deterministic plans in Demo/Mock mode.
- **Depends on:** M6–M9.
- **Verify:** budget enforcement tests; side-effecting tool blocked until approved; injected instructions in retrieved documents cannot invoke unapproved tools; RBAC respected for every tool call.

### M11 — Workflow automation
- **Deliverables:** triggers (manual, schedule, event, webhook with signature verification), versioned workflows chaining pipelines/ML/RAG/agents, run history, UI.
- **Depends on:** M5, M9, M10.
- **Verify:** schedule fires once; webhook replay rejected; step failure → retry/compensation behaviour as specified; workflow runs are tenant-isolated.

### M12 — Hardening
- **Deliverables:** threat model, security headers/CSP, rate-limit coverage review, upload hardening review, dependency and secret scanning green, Locust load test with report, performance budget.
- **Depends on:** M0–M11.
- **Verify:** security checklist complete; load-test report committed; no high/critical unresolved advisories.

### M13 — Public $0 demo
- **Deliverables:** demo mode (FakeProvider default, sandbox orgs with quotas and TTL, seed data with precomputed embeddings), free-tier deployment per [ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md) after re-verifying provider terms, deployment runbook, architecture diagrams, README walkthrough, demo video.
- **Depends on:** M12; user creates any external accounts (only no-card free tiers).
- **Verify:** public URL works end-to-end from a cold start; every AI output in the demo shows the Demo/Mock badge; documented limitations match observed behaviour; no service requires payment details.

### Dependency summary

```
M0 → M1 → M2 → M3
M1, M2      → M4 → M5 → M9
M1, M2      → M6
M4, M6      → M7 → M8
M6, M7, M8, M9 → M10
M5, M9, M10 → M11
M0–M11      → M12 → M13
```

---

## 18. $0 deployment plan and free-tier limitations

Defined in [ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md). **All provider terms below are last-known (mid-2026) and must be re-verified at M13 before use. Any option requiring a credit card or subscription is rejected.**

| Component | Primary candidate | Alternative | Known practical limits (to verify) |
|---|---|---|---|
| Web (Next.js) | Vercel Hobby | Netlify free | Hobby is for non-commercial use (portfolio qualifies); function duration/bandwidth limits |
| API + embedded worker | Hugging Face Spaces (Docker, free CPU) | Render free web service | Spaces: public, sleeps after inactivity, ephemeral disk. Render: sleeps after ~15 min idle, ~1 min cold start, ~512 MB RAM (tight for pandas + sklearn + ONNX), no free background workers |
| PostgreSQL + pgvector | Neon free | Supabase free | ~0.5 GB storage; compute scale-to-zero (Neon) or pause after ~1 week inactivity (Supabase); limited or no point-in-time restore on free plans |
| Redis | None (Postgres fallbacks) | Upstash free | Command/bandwidth quotas — hence not used for the queue |
| Blobs | Postgres-stored small blobs (demo size caps) | Supabase Storage free (~1 GB) | Ephemeral host disks cannot hold blobs |
| Scheduled maintenance | GitHub Actions cron (public repo) | — | Schedule jitter; minimum intervals |
| LLM | FakeProvider (Demo/Mock) | — | No hosted inference in the deployment by design |

**Design consequences:**

- Browser → web origin → `/api/*` rewrite → API, so auth cookies stay first-party across hosts.
- Embedded worker mode; jobs pause while the host sleeps and resume safely via leases.
- Demo corpus embeddings precomputed with the real model and shipped as seed data. Query embeddings run in-process if the host's memory allows; otherwise retrieval falls back to full-text only, and the UI states this explicitly.
- Strict demo quotas (upload size, rows, documents, jobs per hour) and periodic demo data reset.
- Cold starts, sleeping services and storage caps are documented in the README as known limitations.

---

## 19. Risk register

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | No GPU: local LLM slow; small models unreliable at tool calling/structured output | High | Medium | FakeProvider default; constrained JSON schemas; validation + single repair; deterministic fallbacks; measured benchmarks published |
| R2 | pgvector build on Windows fails or is painful | Medium | High (blocks M7 locally) | Follow official `Makefile.win` route with VS 2022 Build Tools; attempt early; fallback: WSL2 distro (would need separate approval); CI unaffected (container image) |
| R3 | Free-tier terms change or impose card requirements | High | High (demo only) | Re-verify at M13; architecture portable (plain Postgres, Docker-able API); local full system always works |
| R4 | Free host RAM too small for API + pandas + sklearn + ONNX | High | Medium | Lazy imports, precomputed embeddings, full-text fallback, prefer higher-RAM free host |
| R5 | RLS misconfiguration silently exposes data | Low | Critical | FORCE RLS, non-owner runtime roles, fail-closed settings, introspection test, negative suite, composite FKs |
| R6 | Job handlers not idempotent → duplicate effects | Medium | High | At-least-once documented; idempotency review checklist; crash/re-run tests per handler |
| R7 | Prompt injection via documents | High | Medium | Untrusted-content handling, no permission escalation from model output, approvals, adversarial fixtures |
| R8 | Unsafe deserialization of model artifacts | Low | Critical | Only platform-produced, sha256-verified artifacts loaded |
| R9 | Accidental interference with PulseDesk (port 5433) | Low | High | ADR-0013 guards: explicit host/port, name-prefix guards, refusal of port 5433 |
| R10 | Scope creep across 14 milestones | High | Medium | Milestone gates, definition of done, deferring non-essential features |
| R11 | Windows-specific tooling issues (path length, line endings, PowerShell vs bash scripts) | Medium | Low | Short repo path, `.gitattributes`, Python-based scripts, CI on Linux catches divergence |
| R12 | Memurai Developer edition licensing/limits | Low | Low | Redis optional everywhere; Postgres fallbacks |
| R13 | English-only embeddings misused on other languages | Medium | Low | Documented limitation; UI notice; no multilingual claims |

---

## 20. Deferred decisions

| Decision | Decide by |
|---|---|
| ~~Exact uv invocation~~ — decided at M0: `python -m uv` everywhere | Done (M0) |
| Migration linter tool (open-source) | M1 |
| Password policy details and session lifetimes | M2 |
| PDF parsing library (license must be MIT/BSD/Apache-compatible with redistribution) | M7 |
| Tracing backend for local visualization (optional, free) | M8 |
| Final free hosting providers | M13 (after re-verification) |
| Optional free email delivery | Post-M13 |

---

## 21. Change control

- This plan changes only through reviewed edits; significant changes require a new or superseding ADR.
- ADRs are immutable once Accepted; changes are made by a new ADR that supersedes the old one.
- Each milestone begins only after explicit user approval and ends with a verification report.
