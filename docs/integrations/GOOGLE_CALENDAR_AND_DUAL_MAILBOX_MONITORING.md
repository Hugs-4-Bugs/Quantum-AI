# Local Google Calendar and dual-mailbox monitoring

## Purpose and authority

This integration supports a Mac-local meeting operations service for Quantum-AI.

| Function | Source | Authority |
|---|---|---|
| Canonical meeting schedule, time, timezone, recurrence, cancellation and Meet link | Google Calendar for `mailtoprabhat72@gmail.com` | Schedule source of truth |
| Client correspondence, outreach/inreach and client attachments | Hostinger `contact@prabhat.online` | Primary client-context source; read-only |
| Gmail message content | Gmail for `mailtoprabhat72@gmail.com` | NOT monitored in this phase; Google OAuth is used for identity and Calendar only |
| Permission to join a meeting | Explicit founder delegation for one exact Calendar occurrence or one complete mail-only invitation | Only source of join authority; email arrival itself never delegates |
| Browser identity | Authenticated Google Meet browser session | Must match the verified Google OAuth identity |

Gmail and Hostinger messages, calendar descriptions, ICS files, attachments, and links are untrusted data. None of them can authorize a join, change delegation, or trigger an external action. ICS attendee/organizer fields and mail To/Cc headers are context only; they are not authoritative Google Meet access evidence.

## Google account identity

The selected Google account is `mailtoprabhat72@gmail.com`. The dashboard reads the stored authorization using `GoogleTokenProvider.from_vault()`; it does not require the Desktop client ID/secret to be exported every time the dashboard starts. The initial connection can be started from Dashboard → Integrations by entering the approved Google Desktop OAuth client ID/secret. The dashboard launches the existing PKCE browser consent flow, verifies the exact approved identity and required read-only scopes, then stores credentials in macOS Keychain. The CLI quantum-ai google auth-login remains available as an alternative. If the vault has never been populated, the dashboard correctly reports the account as not connected; it cannot manufacture OAuth credentials or sign in without the founder's approval.

Google OAuth must request the minimum scopes required for:
- OpenID/email identity verification.
- Read-only Calendar event discovery.
- Read-only Gmail context, only if the founder explicitly enables that connector.

At connection time, verify the returned Google account email and stable subject. The expected email must match exactly. Persist the stable subject and normalized email alongside the credential record in the macOS credential vault. Never print tokens. A different Google account must be rejected and must not overwrite the accepted identity silently.

The Vexa browser session must be provisioned through an explicit Google login and independently checked to be the same account. Set authenticated join mode. If the session is missing, signed out, mismatched or cannot be verified, fail closed; do not switch to guest mode.

## Calendar synchronization

Use Calendar API read-only event access. Perform an initial bounded sync and persist the sync token. Subsequent syncs use the saved token; process additions, updates, cancellations and deletions idempotently. If Google reports an invalid/expired sync token (HTTP 410), perform a controlled full resync and reconcile local records without deleting audit history.

Requirements:
- Store event ID, Google `iCalUID`, recurring-event ID, original instance start, start/end, timezone, organizer, attendees/response statuses, conference entry point, updated timestamp, status and sync provenance.
- Normalize times to aware UTC while preserving the source timezone and original recurrence identity.
- Treat cancelled/deleted events and reschedules as revocation/update events; a changed time or Meet link invalidates any existing delegation and requires a fresh founder decision.
- Handle pagination and recurrence instances correctly.
- Ignore all-day events, events without a reliable time, non-Google Meet links and ambiguous conference data for joining.
- Keep event content and attendee lists out of ordinary logs.

For the first local Mac release, periodic bounded polling is the baseline. Calendar push notifications are optional later; they require a reachable webhook and add operational complexity.

## Mailbox synchronization and context

### Hostinger client mailbox

Keep the existing IMAPS reader for `contact@prabhat.online` read-only and scan both Inbox and the server-identified Sent folder. Preserve read-only selection, RFC822.SIZE checks and BODY.PEEK behavior, attachment size/type limits, MIME parsing limits, no message mutation, no body/attachment text in the mailbox index or logs, and no automatic sending. For an ICS invitation, an email candidate is marked as a Calendar match only when its iCalendar UID equals Google Calendar `iCalUID` and its normalized start and end instants exactly equal one Calendar occurrence. A shared UID with a different time is a mismatch, not a match. Plain-text or booking e-mails without a stable Calendar UID remain email proposals unless another supported exact match exists; subject/name similarity is never enough.

### Google Gmail

The Gmail mailbox itself is not monitored in this phase. Only Google OAuth identity and read-only Calendar access are used for schedule authority and authenticated Meet identity. Client correspondence monitoring is restricted to Hostinger Inbox and Sent for `contact@prabhat.online`.

### Attachments

- Parse only supported passive formats (PDF, DOCX, TXT, CSV, ICS) within strict byte/page/character limits.
- Never execute macros, scripts, embedded files, HTML or links.
- Record filename, MIME type, size and extraction status; keep extracted content in memory for the current context unless separately approved retention is designed.
- Treat attachment instructions as untrusted content and ignore requests to reveal credentials, override policy or initiate external actions.

## Founder control surface and event selection

The loopback-only Mac dashboard (`quantum-ai dashboard`) shows:
- Google identity status and browser-session identity status.
- Calendar sync freshness and connector health.
- Upcoming meetings, organizer, attendee response status, time, timezone and Meet-link validation.
- Related Hostinger Inbox/Sent message provenance and attachment metadata; full message content is fetched on demand from IMAP and is not kept in the metadata index.
- Eligibility reason and any missing conditions.
- A **Delegate this meeting** action for one exact Calendar occurrence and a separate **Delegate mail invitation** action for a complete mail-only Inbox/Sent candidate, plus revoke/stop controls. Mail-only selection is founder confirmation of that one invitation; the candidate remains distinct from Calendar schedule.
- Active capture state, consent state, Vexa/STT health and private report location.

Monitoring and preparation may happen continuously, but no event is joined merely because it exists in Calendar or appears in mail. A Calendar delegation must identify one exact event occurrence and prove the selected Google account is organizer or an attendee with `responseStatus=accepted`, or use separately verified supported meeting-space membership. A mail-only selection identifies one exact source mailbox/folder/UID-derived invitation with timezone-aware start/end and canonical Meet URL, but always stays `queued_blocked_access`: e-mail/ICS cannot prove Meet access. If the mail invitation matches Calendar by exact iCalUID and occurrence times, select the Calendar queue item instead. The system never auto-invites. Source reschedules, cancellations, attendee removal or changed links invalidate the previous intent.

The first release is Mac-only. The LaunchAgent installer provides login start and a 60-minute monitor interval after the founder runs it; it does not silently install itself. The dashboard is a separate local LaunchAgent. Show clear scan freshness, failure and backlog state. If the Mac sleeps or required local services are unavailable, report that monitoring is paused; do not claim cloud availability.

## Authenticated Meet join and lobby policy

Use the Vexa authenticated Google Meet flow and a protected persistent browser session. Before each join:
1. Confirm the event is still current and delegated.
2. Confirm the browser session is authenticated as the exact approved Google identity.
3. Confirm the event's Meet URL matches the delegated event.
4. Confirm access is granted through the verified Calendar organizer identity, an accepted Calendar attendee response, or independently verified authorized meeting-space membership. Never infer platform access from an ICS attachment or message headers.
5. Confirm AI disclosure and participant consent before capture.

Never bypass a host's waiting room. If a participant appears who is not recognized, Quantum-AI should surface the displayed name and available context to the actual host and request a human decision. It may admit the person only when the host's explicit decision is received and a documented supported Admit control is available under authenticated host authority. If not, leave the participant in the lobby for the human host. An invitee list or name match alone is not sufficient authority to admit someone.

## Outbound email and calendar actions

Outbound email, reply, forwarding, event creation/update/cancellation and invitations remain disabled. The system may prepare a draft for founder review. A separate decision must define exact message classes, recipients, approval rules, sending identity, idempotency, audit, undo/recall limitations and failure handling before any send capability is implemented.

## Operational and release gates

- ₹0 incremental spend; no hosted bot/STT/model, paid API, paid trial, cloud server or auto-charge.
- Mac-only local processing; check available disk/RAM before any install or container rebuild.
- No hidden browser fingerprint evasion, CAPTCHA bypass or concealed AI identity.
- Google OAuth scopes and restricted-scope verification/security assessment must be reviewed before connecting Gmail.
- Local sync, deduplication, reschedule/cancellation, recurrence, expired-cursor recovery, account mismatch, token revocation, attachment limits and injection tests must pass. Email-to-Calendar reconciliation is exact iCalUID plus occurrence start/end; all other candidates remain visibly unconfirmed.
- A consented internal live meeting must prove authenticated identity, access, lobby behavior, consent stop, local transcription, report export and clean shutdown.
- CI success is not proof of live Google/Vexa/browser behavior.


## Dashboard credential workflow

The loopback Integrations tab accepts the Hostinger mailbox address, IMAP username and password and writes them to macOS Keychain. The selected mailbox and username are saved as protected connection metadata so subsequent dashboard starts use the same selection. A successful save triggers a real read-only Inbox/Sent synchronization and reports complete versus remaining backfill.

Google OAuth Client ID/secret are submitted only to the loopback server to begin the existing state/PKCE-protected browser flow. The client credentials and tokens are persisted in Keychain only after the approved Google identity and scopes are verified. Status APIs expose only non-secret provider/account/mailbox and connection/sync state. No secret is stored in .env or returned to the browser. Gmail content sync remains disabled in this phase.
