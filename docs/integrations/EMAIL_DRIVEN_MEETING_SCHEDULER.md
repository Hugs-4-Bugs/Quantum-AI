# Email-driven dynamic meeting scheduling

## Purpose

Quantum-AI discovers individual client meetings from the configured Hostinger mailbox. It does not contain a fixed Google Meet URL. Each calendar event has its own event key, Google Meet code, title, organizer, sender, timezone-aware start/end, source mailbox UID, status and approval state.

## Commands

Run from the Quantum-AI repository with the virtual environment active and the read-only mailbox password configured in the current shell:

```bash
quantum-ai meetings sync
quantum-ai meetings list
quantum-ai meetings approve <full-event-key>
quantum-ai meetings watch
```

- `sync` reads up to 100 messages from the last 30 days using IMAP EXAMINE and BODY.PEEK, extracts calendar VEVENTs, and persists bounded invitation metadata. It checks read-only `RFC822.SIZE` metadata first and skips messages larger than 8 MB (or with unverifiable size) without aborting the remaining batch; skip counts are printed.
- `list` displays the separate event records, sender, organizer, schedule, state and actual Meet URL.
- `approve` authorizes only the exact event key. New events and reschedules require approval. Cancelled or unscheduled events cannot be approved.
- `watch` continuously polls read-only email and starts an approved event at its scheduled time. Keep the Mac awake and the watcher running. Stop with Ctrl-C.

The local SQLite registry is stored at `~/.local/share/quantum-ai/meetings.sqlite3` with owner-only file permissions. It stores invitation metadata, not message bodies or attachments.

## Invitation and update rules

- Calendar UID is the stable event identity; mailbox + UID deduplicates repeated/forwarded invitations.
- A higher calendar SEQUENCE updates the event. A changed link or time resets founder approval.
- STATUS:CANCELLED revokes approval, including cancellation messages that omit the Meet URL when the UID matches a stored event.
- DTSTART must be timezone-aware (UTC or a valid TZID). Floating local times are not scheduled.
- Plain-text invitations are accepted only when they contain a canonical Meet URL and an explicit ISO-8601 timezone-aware `Meeting start:` line. Without a reliable event UID, plain-text reschedules cannot be correlated safely.
- Invitations without a valid Meet URL or reliable scheduled time are ignored or marked for review; no join is attempted.
- Email content is untrusted. A URL in a message is not authorization to join.

## Safety and operational limits

- Every new or changed event requires explicit founder approval.
- At scheduled start, the local operator must still disclose the AI identity and confirm participant consent in the capture workflow. The scheduler does not bypass consent or Google Meet host admission.
- Capture remains CAPTURE_ONLY: no LLM inference, AI speech, participant answers, commitments, email sending or mailbox mutation.
- The watcher runs one meeting capture at a time. Overlapping meetings are not supported by this first scheduler implementation; do not approve overlapping events expecting parallel attendance.
- Keep the Mac and local Vexa + local Whisper services running. No hosted STT or paid inference fallback is configured.
- If the watcher is stopped or the Mac sleeps, meetings will not start. Restart the watcher; meetings more than ten minutes past their start are not automatically claimed.
- A failed capture is marked failed and is not automatically retried, preventing duplicate bots. Review the failure before taking manual action.
- Vexa host-side admission remains manual where required. API authentication and local Whisper transcription do not prove successful live meeting admission or end-to-end transcription.

## Separation

Each calendar UID is stored as a distinct event record. The actual Meet URL passed to the capture runner comes from the claimed record, not a global constant. The evidence pipeline and report path are created per event. This prevents a previous client's link or report from being reused for another client's meeting.
