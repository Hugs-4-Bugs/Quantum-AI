# ADR-0017: Separate capture-only mode from conversational inference

- Status: ACCEPTED FOR IMPLEMENTATION
- Date: 2026-12-10

## Context
Quantum-AI's current join policy blocks all meeting participation unless ChatGPT Go inference is authorized. That unnecessarily prevents a non-conversational, consented capture-and-report workflow, even though capturing a transcript does not itself invoke a reasoning model. Participant-triggered inference remains separately restricted pending written provider authorization.

## Decision
Introduce CAPTURE_ONLY as a distinct meeting delegation mode. It may join only the exact delegated meeting when platform support, AI disclosure, participant consent, consent-not-withdrawn, approved media routes and zero-cost policy pass. It does not require Go inference authorization.

FULL_DELEGATION and LATE_ARRIVAL_COVER continue to require Go inference authorization. NOTES_ONLY continues to block joining.

## Consequences
- Capture-only may collect consented transcript evidence and produce a founder-reviewed report.
- Capture-only must never invoke a model, speak, respond to participants, make commitments, or perform external actions.
- A future conversational mode still requires verified plan entitlement and written authorization for the exact participant-triggered workflow.
