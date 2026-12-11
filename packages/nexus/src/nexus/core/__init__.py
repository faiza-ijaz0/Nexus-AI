"""Core: configuration, database sessions, tenant context, errors, IDs, security primitives.

Status: In progress (M1). Every module may depend on core; core depends on no other module.

Layers:
    domain          pure primitives (UUIDv7 IDs, typed errors); no I/O, no frameworks
    application     execution context shared by all entry points (request IDs)
    infrastructure  settings and adapters
    api             HTTP concerns (problem details, request context middleware, health)
"""
