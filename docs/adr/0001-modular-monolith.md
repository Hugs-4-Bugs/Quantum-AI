# ADR-0001: Modular Monolith and Ports/Adapters

- Status: Accepted
- Date: 2026-12-10

## Context
A founder-controlled prototype has one primary principal, strict cost/hardware limits and uncertain external meeting/inference integrations.

## Decision
Start with a modular monolith and explicit ports/adapters. Defer microservices and multi-tenant infrastructure until a proven single-founder vertical slice requires them.

## Consequences
Lower operational footprint, easy adapter replacement, and a requirement for strict module boundaries and contract tests.
