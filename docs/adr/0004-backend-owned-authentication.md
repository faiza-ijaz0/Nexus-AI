# ADR-0004: Backend-owned authentication with HttpOnly sessions and API keys

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** Project owner (decision D2)
- **Related:** ADR-0002, ADR-0012; PROJECT_PLAN.md §11

## Context

The platform needs browser authentication, programmatic access, tenant-aware authorization and revocation. It must not depend on paid identity providers, and authentication logic should be demonstrable, testable and portable across hosts.

## Decision

**Browser sessions**

- Passwords hashed with **Argon2id** (parameters reviewed in M2).
- On login, generate an **opaque 256-bit random token**; store only its **SHA-256 hash** in `sessions` with `user_id`, `created_at`, `last_seen_at`, `idle_expires_at`, `absolute_expires_at`, `revoked_at`, and coarse client metadata.
- Cookie: `HttpOnly`, `Secure` (except plain-HTTP localhost), `SameSite=Lax`, `Path=/`, host-only; `__Host-` prefix in deployed HTTPS environments.
- Rotate the session on login and on privilege change; logout revokes server-side; users can list and revoke their sessions.
- Active organization is explicit per request (path or header), validated against membership; it then sets the tenant context (ADR-0002).

**Same-origin topology**

- The browser only talks to the web origin; Next.js proxies `/api/*` to the FastAPI backend. Session cookies therefore remain **first-party**, avoiding third-party-cookie blocking when web and API are hosted on different domains.

**CSRF**

- `SameSite=Lax` plus verification of `Origin` (and `Sec-Fetch-Site` when present) on all state-changing requests; requests failing verification are rejected.

**API keys**

- Format: public prefix + secret (e.g. `nx_<prefix>_<secret>`); only a hash of the secret is stored. Keys are **org-bound**, **scoped**, optionally expiring, revocable, track `last_used_at`, and are shown once at creation.
- API keys authenticate via `Authorization: Bearer`; they are never accepted from cookies or query strings.

**Authorization**

- RBAC roles per membership: `owner`, `admin`, `member`, `viewer`; checked in application services. RLS is an independent second layer.

**Abuse controls**

- Rate limiting on login, registration and key creation; generic error messages for failed logins (no account enumeration).

**Out of scope initially**

- Email verification and password-reset emails (no free email service assumed); OAuth/SSO. Recorded as *Planned*.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Auth.js in Next.js | Splits auth across two runtimes; API clients need a parallel mechanism anyway |
| Supabase Auth / hosted IdP | Couples the platform to one vendor; free-tier limits; less demonstrable engineering |
| Stateless JWT in browser | Hard revocation; token theft window; storage pitfalls |

## Consequences

- Full control and testability; revocation is immediate.
- Session table lookups on each request (indexed by token hash; cacheable).
- The same-origin proxy is a deployment requirement (ADR-0012).

## Verification

- Tests: session fixation prevented (rotation), idle/absolute expiry, revocation, cookie attributes, CSRF origin rejection, API key scope enforcement and revocation, org-bound keys cannot access other tenants, no secrets in logs, rate limits trigger.
- Playwright: register → login → switch org → logout, asserting HttpOnly first-party cookies.
