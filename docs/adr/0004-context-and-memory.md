# ADR-0004: Durable Source-Backed Context and Memory

- Status: Accepted
- Date: 2026-12-10

## Context
Chat-session context is transient and unavailable to external runtime by default.

## Decision
Use version-controlled documentation for product/architecture/policy, provenance-tagged business context packs, and decision/evidence logs. Agents retrieve relevant docs before work and update them after material changes.

## Consequences
Context is reviewable and portable; time-sensitive facts expire/revalidate; founder-private and client-safe information remain separated.
