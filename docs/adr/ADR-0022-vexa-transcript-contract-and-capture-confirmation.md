# ADR-0022: Vexa transcript contract and capture confirmation

- Date: 2026-12-12
- Status: Accepted for the CAPTURE_ONLY path
- Scope: Local Vexa adapter, transcript bridge, capture supervisor and CLI

## Context

The Vexa Meetings API documents completed transcript segments with `start` and
`end` relative offsets. Earlier Vexa 0.x transcript responses used
`start_time` and `end_time`. The Quantum-AI bridge originally accepted only the
legacy spelling, which could reject current responses even when local STT was
healthy.

A successful `POST /bots` indicates that Vexa accepted a bot request. It does
not prove the bot was admitted to the Google Meet call or that finalized
transcription is flowing. Producing a report after an empty polling period can
mislead an operator into believing capture succeeded.

## Decision

1. Support both current `start`/`end` and legacy
   `start_time`/`end_time` relative offset fields.
2. Prefer `absolute_start_time` / `absolute_end_time` when both are supplied
   with explicit timezone offsets; reject partial or timezone-naive absolute
   pairs.
3. If both current and legacy relative spellings appear in one segment, require
   exact value agreement; otherwise reject the segment.
4. Verify local Vexa API authentication and the local, self-hosted STT route
   before displaying the meeting disclosure/consent prompt.
5. Treat `POST /bots` as a join request, not confirmed admission.
6. Require at least one newly accepted finalized transcript segment within a
   bounded startup timeout (default 120 seconds) before capture can complete.
7. If no finalized segment arrives, stop the remote bot and do not export an
   empty report.
8. Record bot request acceptance and first finalized transcript as distinct
   metadata-only audit events.
9. Remain CAPTURE_ONLY: no inference, speech, participant response or
   commitment is added by this decision.

## Consequences

- Current and legacy Vexa transcript contracts are supported without silently
  guessing when a payload mixes incompatible timestamp values.
- Operators get a clear failure instead of a plausible-looking empty report
  when bot admission, meeting capture or STT is not working.
- The doctor/preflight commands do not join meetings or mutate Docker
  containers, volumes or credentials.
- Real Google Meet admission, local Vexa response compatibility, diarization,
  participant consent and end-to-end report generation still require a
  founder-controlled live test.
