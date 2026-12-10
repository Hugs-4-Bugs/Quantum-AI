# ADR-0002: ChatGPT Go as the Only Permitted Reasoning Path

- Status: Accepted, subject to external authorization
- Date: 2026-12-10

## Context
Founder requires existing ChatGPT Go as sole reasoning engine, with no API billing or second/local model.

## Decision
Use only an official, authorized ChatGPT plan-usage integration if this app and intended delegated/background use are eligible under current terms. Authentication is not inference entitlement. No private endpoints, cookie reuse, UI automation as API, API key, proxy or fallback model.

## Consequences
Live reasoning remains blocked until valid client authorization and inference test succeed. Respect quotas, plan limits and revocation. If route unavailable, report BLOCKED.
