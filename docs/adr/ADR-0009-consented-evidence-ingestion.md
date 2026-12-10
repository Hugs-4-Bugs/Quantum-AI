# ADR-0009: Consent-gated in-memory transcript evidence ingestion

- Date: 2026-12-10
- Status: ACCEPTED — implemented in PR #12; CI passed

## Context
Quantum-AI needs a reliable bridge between a future transcription adapter and evidence-based founder-only meeting reports. Vexa's live deployment and transcript payload contract are not yet verified. Participant-triggered SIWC inference remains blocked pending written OpenAI clarification.

## Decision
Introduce a vendor-neutral evidence ingestion port that accepts normalized final transcript segments only while meeting consent is active. It deduplicates segment IDs, requires timezone-aware timestamps, bounds text and segment counts, records confidence only when supplied, and labels speakers as unverified unless the founder/operator explicitly maps a speaker ID. Evidence is held in memory only. Consent withdrawal immediately closes the pipeline and purges its in-memory transcript evidence.

## Consequences
- This is not a Vexa integration, audio capture, diarization engine, summarizer or autonomous report generator.
- It creates stable source references for a later founder-reviewed report.
- No model call, raw audio, persistent transcript, or external side effect is introduced.
- A future durable transcript store requires a separate retention/consent decision and ADR.
- A future Vexa adapter must normalize the exact upstream schema and pass integration tests before this port is called live.

## Validation
PR #12: GitHub Actions run #126 passed all steps, including project install, deterministic core tests and mandatory context-file validation. Local Mac integration test remains pending.
