"""Observability: logging, OpenTelemetry tracing and Prometheus metrics infrastructure.

Status: In progress (structured logging in M1; tracing/metrics in M8). Domain trace views
(LLM calls, agent steps, job attempts) are served by their owning modules, not by this module.
"""
