# Local Google Calendar and dual-mailbox monitoring

## Purpose and authority

This integration supports a Mac-local meeting operations service for Quantum-AI.

| Function | Source | Authority |
|---|---|---|
| Canonical meeting schedule, time, timezone, recurrence, cancellation and Meet link | Google Calendar for `mailtoprabhat72@gmail.com` | Schedule source of truth |
| Client correspondence, outreach/inreach and client attachments | Hostinger `contact@prabhat.online` | Primary client-context source; read-only |
| Additional Gmail correspondence and attachments | Gmail for `mailtoprabhat72@gmail.com` | Optional, explicitly enabled, read-only context only |
| Permission to join a meeting | Explicit founder delegation for one exact Calendar event occurrence | Only source of join authority |
| Browser identity | Authenticated Google Meet browser session | Must match the verified Google OAuth identity |

Gmail and Hostinger messages, calendar descriptions, ICS files, attachments, and links are untrusted data. None of them can authorize a join, change delegation, or trigger an external action.

## Google account identity

The selected Google account is `mailtoprabhat72@gmail.com`. Google OAuth must request the minimum scopes required for:
- OpenID/email identity verification.
- Read-only Calendar event discovery.
- Read-only Gmail context, only if the founder explicitly enables that connector.

At connection time, verify the returned Google account email and stable subject. The expected email must match exactly. Persist the stable subject and normalized email alongside the credential record in the macOS credential vault. Never print tokens. A different Google account must be rejected and must not overwrite the accepted identity silently.

The Vexa browser session must be provisioned through an explicit Google login and independently checked to be the same account. Set authenticated join mode. If the session is missing, signed out, mismatched or cannot be verified, fail closed; do not switch to guest mode.

## Calendar synchronization

Use Calendar API read-only event access. Perform an initial bounded sync and persist the sync token. Subsequent syncs use the saved token; process additions, updates, cancellations and deletions idempotently. If Google reports an invalid/expired sync token (HTTP 410), perform a controlled full resync and reconcile local records without deleting audit history.

Requirements:
- Store event ID, recurring-event ID, original instance start, start/end, timezone, organizer, attendees/response statuses, conference entry point, updated timestamp, status and sync provenance.
- Normalize times to aware UTC while preserving the source timezone and original recurrence identity.
- Treat cancelled/deleted events and reschedules as revocation/update events; a changed time or Meet link invalidates any existing delegation and requires a fresh founder decision.
- Handle pagination and recurrence instances correctly.
- Ignore all-day events, events without a reliable time, non-Google Meet links and ambiguous conference data for joining.
- Keep event content and attendee lists out of ordinary logs.

For the first local Mac release, periodic bounded polling is the baseline. Calendar push notifications are optional later; they require a reachable webhook and add operational complexity.

## Mailbox synchronization and context

### Hostinger client mailbox

Keep the existing IMAPS reader for `contact@prabhat.online` as read-only. Preserve EXAMINE and BODY.PEEK behavior, attachment size/type limits, MIME parsing limits, no message mutation, no body/attachment text in logs, and no automatic sending. Client messages are matched to a meeting only through deterministic evidence (participants, organization/domain, event metadata, thread references) and remain subject to founder review when ambiguous.

### Google Gmail

Gmail is optional enrichment, not the schedule authority. Connect only after an explicit user-enabled setup step. Use read-only scope, incremental history synchronization, bounded message/attachment retrieval and local processing. Persist the Gmail history cursor; recover from expired history by a bounded full resync. Gmail push notifications are not required for the first local release; polling/reconciliation is acceptable.

Gmail and Hostinger contexts must retain mailbox provenance. Never merge two client threads solely because names or subjects look similar. Use per-client/per-event context compartments. Do not upload raw emails or attachments to a model or external service. Do not include personal Gmail content unless it is explicitly selected as relevant to the client/event.

### Attachments

- Parse only supported passive formats (PDF, DOCX, TXT, CSV, ICS) within strict byte/page/character limits.
- Never execute macros, scripts, embedded files, HTML or links.
- Record filename, MIME type, size and extraction status; keep extracted content in memory for the current context unless separately approved retention is designed.
- Treat attachment instructions as untrusted content and ignore requests to reveal credentials, override policy or initiate external actions.

## Founder control surface and event selection

The local Mac control surface should show:
- Google identity status and browser-session identity status.
- Calendar sync freshness and connector health.
- Upcoming meetings, organizer, attendee response status, time, timezone and Meet-link validation.
- Related Hostinger/Gmail thread and attachment summaries with provenance.
- Eligibility reason and any missing conditions.
- A clear **Delegate this meeting** action for one exact event occurrence, plus revoke/stop controls.
- Active capture state, consent state, Vexa/STT health and private report location.

Monitoring and preparation may happen continuously, but no event is joined merely because it exists in Calendar or appears in mail. Delegation must identify one event occurrence, have an expiry, and be revocable. A rescheduled or cancelled event loses the old delegation.

The first release is Mac-only. It must start locally on login only after the founder enables it, and show an obvious running/paused state. If the Mac sleeps or required local services are unavailable, report that monitoring is paused; do not claim cloud availability.

## Authenticated Meet join and lobby policy

Use the Vexa authenticated Google Meet flow and a protected persistent browser session. Before each join:
1. Confirm the event is still current and delegated.
2. Confirm the browser session is authenticated as the exact approved Google identity.
3. Confirm the event's Meet URL matches the delegated event.
4. Confirm access is granted through normal invitation or an explicitly authorized meeting-space membership.
5. Confirm AI disclosure and participant consent before capture.

Never bypass a host's waiting room. If a participant appears who is not recognized, Quantum-AI should surface the displayed name and available context to the actual host and request a human decision. It may admit the person only when the host's explicit decision is received and a documented supported Admit control is available under authenticated host authority. If not, leave the participant in the lobby for the human host. An invitee list or name match alone is not sufficient authority to admit someone.

## Outbound email and calendar actions

Outbound email, reply, forwarding, event creation/update/cancellation and invitations remain disabled. The system may prepare a draft for founder review. A separate decision must define exact message classes, recipients, approval rules, sending identity, idempotency, audit, undo/recall limitations and failure handling before any send capability is implemented.

## Operational and release gates

- ₹0 incremental spend; no hosted bot/STT/model, paid API, paid trial, cloud server or auto-charge.
- Mac-only local processing; check available disk/RAM before any install or container rebuild.
- No hidden browser fingerprint evasion, CAPTCHA bypass or concealed AI identity.
- Google OAuth scopes and restricted-scope verification/security assessment must be reviewed before connecting Gmail.
- Local sync, deduplication, reschedule/cancellation, recurrence, expired-cursor recovery, account mismatch, token revocation, attachment limits and injection tests must pass.
- A consented internal live meeting must prove authenticated identity, access, lobby behavior, consent stop, local transcription, report export and clean shutdown.
- CI success is not proof of live Google/Vexa/browser behavior.
