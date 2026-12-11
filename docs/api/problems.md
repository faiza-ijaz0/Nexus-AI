# API problem types

Every NEXUS AI API error is an [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
`application/problem+json` document. Its `type` member links to a section of this page.

```json
{
  "type": "https://github.com/faiza-ijaz0/Nexus-AI/blob/main/docs/api/problems.md#not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "The requested resource was not found.",
  "instance": "/items/{item_id}",
  "code": "not_found",
  "request_id": "0193b0d2-5c1e-7a4b-9f00-3c2d1e0f4a5b"
}
```

| Member | Meaning |
|---|---|
| `type` | URI of the problem type (a section below), or `about:blank` for plain HTTP errors |
| `title` | Short summary of the problem type; the same for every occurrence |
| `status` | HTTP status code |
| `detail` | Client-safe explanation of this occurrence (optional) |
| `instance` | Route template that handled the request (optional). The raw path is never echoed, because it can contain user input |
| `code` | Stable machine-readable code. Clients should branch on `code`, not on `title` or `detail` |
| `request_id` | Correlation ID, also returned in the `X-Request-ID` header and recorded in the server logs |

Error documents never contain stack traces, SQL, secrets or submitted input values.

Accessing another tenant's resource returns `not-found`, exactly as an unknown route or a
missing resource does, so the response never reveals that the resource exists
([ADR-0002](../adr/0002-multi-tenant-isolation.md)).

## Problem types

### not-found

`404`, code `not_found`. The resource does not exist, or belongs to another tenant. Unknown
routes return the same document, with no `instance`.

### conflict

`409`, code `conflict`. The request conflicts with the resource's current state, for example
a stale optimistic-lock version. Extension members can describe the current state.

### invalid-input

`422`, code `invalid_input`. The request is well-formed but breaks a business rule.

### validation-failed

`422`, code `validation_failed`. The request does not match the API schema. An `errors` array
lists each problem as `{ "loc": [...], "msg": "...", "type": "..." }`, where `loc` is the path
to the field (for example `["query", "limit"]`). Submitted values are not included.

### authentication-required

`401`, code `authentication_required`. The caller is not authenticated.

### permission-denied

`403`, code `permission_denied`. The caller is authenticated but may not perform this action
within their own tenant.

### rate-limited

`429`, code `rate_limited`. Too many requests. When known, a `Retry-After` header gives the
number of seconds to wait.

### dependency-unavailable

`503`, code `dependency_unavailable`. A required service (database, storage, model provider)
is temporarily unavailable. Retrying later may succeed.

### internal-error

`500`, code `internal_error`. An unexpected error. The `detail` is always generic; use
`request_id` to find the logged cause.

## Plain HTTP errors

Other HTTP errors raised by routing, such as `405 Method Not Allowed`, use `"type": "about:blank"`.
Their `title` is the RFC 9110 reason phrase and their `code` is its snake-case form, for example
`method_not_allowed` or `unprocessable_content`. These values are fixed by NEXUS AI and do not vary
with the server's Python version. Relevant headers such as `Allow` are kept.
