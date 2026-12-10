# Security Policy

## Supported versions

NEXUS AI is pre-release (milestone M0). Only the `main` branch receives fixes.

## Reporting a vulnerability

Please **do not open a public issue**. Report vulnerabilities privately through GitHub's
**"Report a vulnerability"** button (Security tab → Advisories) for this repository.

Include affected component, reproduction steps, impact, and any suggested fix. You will
receive an acknowledgement as soon as practical; this is a personal portfolio project with
no formal SLA.

## Scope and design

Security requirements are defined in
[PROJECT_PLAN.md §11](PROJECT_PLAN.md#11-security-requirements) and the ADRs, notably
tenant isolation ([ADR-0002](docs/adr/0002-multi-tenant-isolation.md)) and authentication
([ADR-0004](docs/adr/0004-backend-owned-authentication.md)). The public demo
([ADR-0012](docs/adr/0012-zero-budget-deployment-strategy.md)) is not intended to store real
or sensitive data.
