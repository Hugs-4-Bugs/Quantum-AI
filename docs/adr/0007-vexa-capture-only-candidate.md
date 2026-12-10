# ADR-0007: Vexa Is a Capture-Only Candidate Until Speech Is Proven

- Status: Accepted evaluation decision
- Date: 2026-12-10

## Context
A meeting agent needs join, capture, transcription, reasoning and speech. Vexa stable v0.12.28 offers bot join and live transcripts, but its own open-core README says interactive speech/control endpoints return 404. v0.13.1 is alpha with unresolved operational/security limitations.

## Decision
Treat Vexa v0.12.28 as a capture/transcript candidate only. Do not select it as a complete voice meeting runtime and do not install until host resources, local transcription, data egress and licensing are evaluated. Reject v0.13.1 for production use.

## Consequences
Speech injection requires a separately proven implementation. Hosted Vexa and hosted transcription are excluded by zero-cost/private-data constraints. No client deployment based on transcription-only capability.
