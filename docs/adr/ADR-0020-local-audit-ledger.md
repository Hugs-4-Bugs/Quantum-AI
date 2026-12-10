# ADR-0020: Local append-only audit ledger

- Status: ACCEPTED
- Date: 2026-12-10

## Context

The meeting workflow requires auditable evidence of delegation, consent, bot lifecycle and report creation without retaining transcript content or personal data in the audit stream.

## Decision

- Add a local JSONL audit ledger with SHA-256 hash chaining.
- Acquire an exclusive OS file lock for each append, validate the existing chain before extending it, write with owner-only file permissions and fsync.
- Fail closed before remote meeting join if the ledger is corrupt or cannot be appended.
- Store only opaque delegation/meeting identifiers, actor references, event type, timestamp and bounded reason codes.
- Never store raw audio, transcript text, participant names/emails, credentials, prompts or sensitive report content.
- Keep the ledger local; do not claim remote immutability or signed non-repudiation.

## Consequences

Tampering and truncation are detectable when verifying the chain. Local filesystem administrators can still replace the entire ledger or remove it; production deployment would require a separately approved secure backup/retention design. The ledger is not a substitute for consent records held by the meeting platform.
