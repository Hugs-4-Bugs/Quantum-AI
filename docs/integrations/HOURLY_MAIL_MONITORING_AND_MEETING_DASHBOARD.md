# Local meeting operations dashboard and hourly mailbox monitor

## Operating model

Quantum-AI continuously discovers and organises meetings. It does **not** infer permission to attend from an email or calendar entry. The founder explicitly delegates one event occurrence in the dashboard; once delegated, the local Mac service may join it automatically at the scheduled time if all access, identity, disclosure, consent and runtime checks pass.

## Sources of truth

| Data | Source | Rule |
|---|---|---|
| Confirmed schedule, timezone, recurrence, cancellations and Google Meet link | Google Calendar for `mailtoprabhat72@gmail.com` | Canonical schedule |
| Client invitations received | Hostinger Inbox for `contact@prabhat.online` | Discover candidates and context |
| Meeting invitations/proposals sent by the founder | Hostinger Sent special-use mailbox | Discover candidates and context |
| Google Meet participant identity | Authenticated Google session for `mailtoprabhat72@gmail.com` | Required join identity |
| Permission to join | Explicit founder delegation in local dashboard | Per exact event occurrence |

Mail is read-only. Quantum-AI does not send invitations, replies, reminders, follow-ups or any other email. The founder sends those manually.

## Inbox and Sent discovery

The monitor connects to `imap.hostinger.com:993` using TLS and the existing Hostinger mailbox credentials supplied securely at runtime.

1. On initial startup, list folders and identify Inbox and the server's Sent folder. Prefer the IMAP `\\Sent` special-use attribute (RFC 6154); conservative name fallbacks may be used only when special-use metadata is absent. If Sent cannot be identified safely, report it as unavailable.
2. Backfill existing messages in bounded UID batches, oldest first. Keep a separate cursor for each folder, keyed by mailbox, folder and UIDVALIDITY. The dashboard shows initial-backfill progress and remaining backlog.
3. Every hour, fetch messages whose UIDs are newer than the stored cursor. After sleep/offline time, catch up from the last committed cursor. Run a bounded recent-message reconciliation to detect reschedules or corrections that arrive by editing/replacing recent content.
4. Use read-only folder selection, RFC822.SIZE metadata and BODY.PEEK. Never mark messages as read, set flags, move, delete, copy, append, send or mutate folders.
5. Do not advance a cursor until a batch has been parsed and its bounded metadata stored. If UIDVALIDITY changes, start a new scan for that folder while preserving prior local history.
6. Initial backfill is bounded (maximum 1,000 messages per folder per run by default). If backlog remains, keep scanning on subsequent scheduled runs and show backlog prominently.

Each indexed message shows source folder (Inbox/Sent), sender, recipients, subject, date, attachment names/types/sizes/extraction status and whether it contains a meeting candidate. Raw message bodies and extracted attachment text are transient; the mailbox index stores metadata only. The dashboard does not expose full email contents by default.

## Meeting candidate extraction and matching

- Parse standard ICS/VCALENDAR invitations and updates, including event UID, sequence, start/end, timezone, cancellation and organizer.
- Parse canonical Google Meet URLs and only explicit, timezone-aware plain-text start times or supported structured booking notifications.
- Associate both incoming and outgoing copies of the same ICS event through the event UID and deduplicate.
- Match mail candidates to Google Calendar using event identity/recurrence instance, time, organizer/attendees and Meet URL. Do not merge based only on similar names or subject lines.
- A Calendar event is a **confirmed scheduled meeting**. A date/link found only in email is an **email proposal/candidate** until corroborated; missing timezones, ambiguous natural-language dates and conflicting details are **Needs review**. Same-UID exact matches must use Calendar; same-UID/different-time and ambiguous matches cannot be delegated as mail-only events.
- A later cancellation/reschedule or changed Meet link updates the dashboard and invalidates a previous attendance delegation.

## Dashboard information architecture

### 1. Overview
- Next meeting, today's agenda and next seven days.
- Mailbox scan freshness, last successful scan, Inbox/Sent folder health and first-backfill progress.
- New messages since last scan, meeting candidates found, Calendar matches, unconfirmed proposals and conflicts.
- Vexa/local STT readiness, verified Google identity, authenticated browser session, consent state and global Stop control.

### 2. Inbox
- All indexed received messages with sender, subject, received time, attachments and meeting-candidate marker.
- Search by sender, recipient, subject or date; filter by meeting-candidate marker. The reader does not mark messages read or alter flags.
- Message provenance and related meeting link.

### 3. Sent
- All indexed sent messages with recipient(s), subject, sent time, attachments and meeting-candidate marker.
- Outgoing meeting invitations/proposals and their matching replies or Calendar events.
- No send button or automatic sending action.

### 4. Meeting Pipeline
- Every meeting candidate from Inbox, Sent and Google Calendar.
- Source evidence (exact Inbox/Sent folder and UID or Calendar event/iCalUID), client/organisation, organizer, attendees, date/time/timezone, duration, Meet URL, recurrence, match status and confidence. Calendar matches require equal iCalUID plus exact normalized start/end instants.
- Statuses: Proposed from email, Calendar confirmed, Needs review, Conflict, Cancelled, Delegated, Joining, Waiting for host, Consent pending, Capturing, Completed, Failed safely.

### 5. Upcoming Schedule
- Day/week agenda, chronological order, client labels, source, Calendar confirmation and timezone.
- Overlapping meetings are highlighted; automatic parallel attendance is disabled.
- Missing Meet URL, wrong Google invite identity and access restrictions are highlighted before event time.

### 6. Attendance Queue
- Founder may select either a confirmed Calendar event or an exact mail-only invitation from Inbox/Sent and choose one of two modes. A mail-only selection is an explicit founder confirmation of that particular invitation; it stays labelled as mail-only and does not create or modify a Calendar event.
- A mail-only candidate can be explicitly selected only when it has a full timezone-aware start and end and a canonical Google Meet URL. Selection records founder intent but always remains `queued_blocked_access`: e-mail headers and ICS organizer/attendee fields are untrusted and cannot prove Google Meet access. If the same iCalUID and exact occurrence are present in Google Calendar, use that Calendar entry instead; its organizer ownership or attendee `responseStatus=accepted` is the access evidence. Otherwise a separately verified supported meeting-space membership is required. No automatic invitation is sent.
- Founder selects a specific Calendar event or explicitly confirms one exact unmatched mail invitation and chooses one of two modes:
  - **Join alongside me** (`WITH_FOUNDER`): Quantum-AI joins as an additional disclosed participant while the founder also attends.
  - **Attend on my behalf** (`ON_BEHALF`): Quantum-AI joins as the disclosed AI representative when the founder is absent.
- Both modes are CAPTURE_ONLY in the current release: no participant-facing speech, no answers, no negotiation, no commitments. They capture only after required disclosure and consent, then create a private evidence-linked report.
- Delegation is per event occurrence, expiring and revocable. The selected mode is visible in the dashboard and audit history.
- No meeting is joined simply because it appears in Inbox, Sent or Calendar. A mail-only choice records intent only and remains `queued_blocked_access`: e-mail/ICS cannot prove Meet admission. The event must be visible in verified Google Calendar with organizer or `responseStatus=accepted` access, or authorized meeting-space membership must be independently verified. Calendar UID/time conflicts and ambiguous matches are blocked. An explicit selection writes a local, event-scoped intent only; it does not start Vexa. The eventual join remains blocked until authenticated Vexa identity, meeting access, disclosure, consent and local readiness are verified.

### 7. Attendance History and Reports
- Previous delegated meetings, selected mode, join/leave outcomes, consent result, failures, report location and evidence references.
- Private report summaries, extracted decisions/action items clearly marked as needing founder review.
- Reports are never emailed or shared externally automatically.

### 8. System Health
- Google OAuth identity and scope status; expected account is `mailtoprabhat72@gmail.com`.
- Browser session identity verification, Hostinger connection and discovered folder list.
- Calendar sync status, Inbox/Sent cursor/UIDVALIDITY, scanned message counts, backlog and skipped oversized messages.
- Local Vexa API, local Whisper/STT route, storage/disk, Mac sleep/uptime, scheduled-run timestamps and log redaction.
- Clear blocker messages and a global local Stop/Pause control.

## Meeting behaviour and authority

### Join preflight
Before the local service creates a Vexa bot:
1. The founder's delegation is current and references either the exact Calendar occurrence or exact mail invitation and Meet URL.
2. The source event remains current and has not been cancelled/rescheduled; for mail-only source, the registry's UID/sequence/time/link must still match the selected invitation.
3. The Vexa browser is authenticated as exactly `mailtoprabhat72@gmail.com`; no guest fallback.
4. The Google account is proven by the verified Calendar record to be organizer or an attendee with `responseStatus=accepted`, or by separately verified supported meeting-space membership. For a mail-only proposal, e-mail/ICS attendee data is not access proof and the intent stays `queued_blocked_access`; if an exact Calendar occurrence exists, use its Calendar queue entry. Do not auto-invite or bypass host admission.
5. Vexa and local STT are healthy and zero-cost; recording/transcription egress is documented.
6. AI identity and recording/transcription notice have been provided and required participant consent/platform permission are present.

### Lobby and unexpected participants

Quantum-AI does not grant meeting access to other people based on invitation names alone. Unexpected participants remain in the lobby. The actual host is shown their display identity and decides whether to admit them. The current Meet/Vexa integration does not provide a verified supported Admit action, so a human host must operate the lobby. No hidden bypass or display-name impersonation.

### Speech and representation

The current approved phase is capture-only. Quantum-AI identifies itself as an AI representative and does not claim to be Prabhat. It cannot converse, answer questions, make promises or represent that it has authority to negotiate. Participant-facing speech remains disabled until a separate provider authorization, privacy/policy review, audio-route acceptance and superseding ADR pass.

### Local schedule

A macOS LaunchAgent should run one monitor/sync command at login and every 60 minutes while the Mac is awake. A run after wake catches up from the last UID/sync cursor. Dashboard availability and monitoring stop during shutdown/sleep; there is no cloud relay or phone control in this phase.

## Current implementation status

Implemented on the PR #57 feature branch:
- Read-only incremental Google Calendar sync for `mailtoprabhat72@gmail.com`, including stored iCalUID and existing-database migration.
- Hostinger Inbox and server-identified Sent discovery; bounded UID/UIDVALIDITY backfill, retry-safe cursor advancement, metadata-only index, and on-demand read-only message/attachment viewing.
- Local mailbox password and Google OAuth client configuration stored in macOS Keychain for scheduled runs.
- Loopback dashboard with Overview, paginated/searchable Inbox and Sent, on-demand message viewer, Meeting Pipeline, Upcoming Schedule, Attendance Queue, Reports and System Health.
- Mail-to-Calendar matching by exact iCalUID and exact start/end occurrence; ambiguous/time-mismatched and mail-only candidates remain visibly unconfirmed.
- Per-event `WITH_FOUNDER` / `ON_BEHALF` delegation and revoke controls for Calendar events and complete mail-only invitations. Mail attendee emails are extracted from ICS for context only; mail-only intents always remain `queued_blocked_access` because e-mail/ICS cannot prove Meet access. Exact iCalUID/time matches must be selected through Calendar, with organizer or accepted-attendee proof. Source changes/cancellations invalidate the intent. These controls only write local records; **they do not start a Vexa bot**.
- macOS LaunchAgent installer for the hourly monitor and local dashboard.

CI evidence on the current branch: Foundation validation run #411 passed dependency installation, JSON contracts, **279 deterministic tests** and mandatory context-file checks. Vexa overlay workflow run #148 passed guarded patch validation, join-module tests, TypeScript build and thin Dockerfile validation. These are CI checks only; live Mac and authenticated Meet acceptance remain unverified.

Not live-verified: Hostinger credentials/folder names, complete mailbox backfill, Google reauthorization and live Calendar sync, dashboard on the founder's Mac, LaunchAgent installation, or any live Meet session.

Authenticated Vexa join remains BLOCKED under ADR-0025: current Vexa v0.12.28 restore path depends on S3 userdata storage, the local storage sidecar mismatch is unresolved, browser stealth/fingerprint spoofing must be removed, and the Google OAuth identity is not yet proven to be the browser-session identity. No bot is started by the Attendance Queue. CAPTURE_ONLY remains the only permitted runtime; participant-facing speech is disabled.


## Authenticated Vexa join remains blocked

The exact Vexa v0.12.28 implementation supports an authenticated bot only when a
browser profile has been provisioned and the configured S3 userdata storage can
restore it for each bot run. The currently deployed local storage sidecar has a
known credential/version mismatch from the founder's earlier test log. The
browser code also includes stealth/fingerprint-spoofing behavior. ADR-0025
requires those behaviors to be removed, the profile store to be repaired without
deleting data, and the browser identity to be tied to the approved Google
identity before any auto-join can be activated.
