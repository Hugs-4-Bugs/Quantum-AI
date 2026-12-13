# ADR-0024: Hourly Inbox/Sent discovery, meeting dashboard, and attendance modes

- Status: ACCEPTED FOR IMPLEMENTATION
- Date: 2026-12-13
- Builds on: ADR-0023
- Scope: Mac-only, ₹0 incremental spend, local monitoring of Hostinger `contact@prabhat.online` and Google Calendar for `mailtoprabhat72@gmail.com`.

## Context

Client correspondence occurs in Hostinger `contact@prabhat.online`. Both received invitations and founder-sent meeting proposals/invitations are important: received messages live in Inbox, sent messages in the server's Sent special-use mailbox. The founder wants a continuously updated dashboard, refreshed hourly, without manually copying meeting URLs or approving every email. Meeting attendance is a separate action: the founder explicitly selects a discovered event and chooses whether Quantum-AI joins alongside the founder or attends in the founder's place.

## Decisions

1. **Mailbox coverage** — Scan Inbox and the IMAP mailbox identified as `\\Sent` using server LIST metadata. If special-use is unavailable, accept only conservative documented name fallbacks; if no Sent folder can be identified, show a clear health warning and do not claim Sent is monitored. Do not create, rename, move or otherwise mutate folders.
2. **First-run backfill** — Backfill all existing messages in the selected folders using ascending IMAP UIDs, bounded batches and a durable cursor per mailbox/folder/UIDVALIDITY. The dashboard must display backlog progress until the initial scan completes.
3. **Hourly update** — A macOS LaunchAgent runs a one-shot local sync at login and every 60 minutes while the Mac is awake. Each run scans UIDs newer than the stored cursor; after sleep/offline periods it catches up from the last cursor. A UIDVALIDITY change starts a new folder scan while preserving old local audit/history metadata. No external webhook, cloud host, or paid scheduler.
4. **Read-only operation** — Use IMAP EXAMINE/read-only selection, metadata fetches and BODY.PEEK only. No STORE, Seen updates, move, delete, send, reply, forward, folder mutation or calendar mutation. Do not send meeting invitations automatically; founder sends invitations manually.
5. **Data retention** — Parse message bodies and passive attachments in memory. Persist only bounded metadata: mailbox/folder/UID identity, sender, recipients, subject, date, attachment names/types/sizes/extraction status, detected meeting candidate flag, scan times and cursor. Do not persist raw email bodies or attachment text in the mailbox index. Never pass mail/attachments to external models by default.
6. **Meeting detection** — Extract ICS/VCALENDAR events, explicit timezone-aware dates, canonical Google Meet links, organizer, attendee addresses and supported structured booking formats. Correlate ICS candidates with Calendar by exact `iCalUID` and exact occurrence start/end instants. Store the actual source folder (Inbox or Sent) and UID as provenance. A shared UID with a different occurrence time is a conflict, not a second independent meeting. Exact matches must be operated from the Calendar entry; ambiguous/time-mismatched candidates cannot be selected for mail-only delegation. A mail-only proposal may be explicitly selected by the founder to create a local intent record, but e-mail/ICS contents do not establish Google Meet access and the resulting intent stays `queued_blocked_access` until verified Calendar presence or authorized meeting-space membership is independently proven. Missing timezones/ends/links and ambiguous natural-language dates are rejected or marked Needs review.
7. **Schedule and source authority** — Google Calendar remains the canonical confirmed schedule. Inbox/Sent are discovery and client-context sources. An event appearing only in mail remains a mail-only candidate/proposal; it is not silently added to Calendar or described as Calendar-confirmed. The founder may explicitly select that exact complete invitation from the Attendance Queue, which confirms the selected invitation as the source for a one-time attendance instruction without mutating Calendar.
8. **Dashboard** — Provide Overview, Inbox, Sent, Meeting Pipeline, Upcoming Schedule, Attendance Queue, Reports and System Health. Display mailbox health, last successful scan, scan age, number of indexed messages, initial-backfill backlog, skipped oversized messages, upcoming events, conflicts, meeting-source provenance, extracted attendee details, event/link confidence, Google identity verification, browser-session verification, Vexa/STT health, consent and recent attendance/report status. Search and filter must not display secrets or full attachment text by default.
9. **Attendance modes** — The founder can explicitly delegate one exact Calendar occurrence or one exact mail-only invitation in one of two modes:
   - `WITH_FOUNDER`: join the same meeting while the founder is present. Initial phase is CAPTURE_ONLY; microphone/camera off and no participant-facing speech.
   - `ON_BEHALF`: join without the founder as the disclosed AI representative. Initial phase is also CAPTURE_ONLY; it can listen/capture only after required consent and produce a private report. It cannot answer, negotiate, promise, or claim to have completed work.
   Delegation is event-specific, expires at the event end plus a short cleanup window, is revocable, and is invalidated by cancellation, reschedule, changed Meet link or account/session mismatch.
10. **No automatic attendance from email** — Mailbox content, Calendar event creation, invitations or sender text never grants join permission. The founder may select one exact, complete mail-only invitation to record a local attendance intent, but that intent remains `queued_blocked_access`: e-mail headers and ICS organizer/attendee fields cannot prove Google Meet admission. If the mail invitation has a Google Calendar iCalUID match with the exact start/end occurrence, it must be selected from the Calendar queue instead. A same-UID/different-time or ambiguous Calendar occurrence is blocked from mail-only selection. The mail-only intent does not add/update Calendar and cannot enable a bot. A future join worker could proceed only after independent platform access, authenticated identity, disclosure, consent and local runtime gates pass. Current code only records the intent; it does not start Vexa.
11. **Google access and identity** — Join as verified `mailtoprabhat72@gmail.com` using the supported authenticated Vexa session. For a Calendar event, the account must be organizer or an attendee whose Google Calendar `responseStatus` is `accepted`, or be an explicitly authorized meeting-space member verified through supported platform evidence. `needsAction`, `tentative`, `declined`, absent response state, display-name similarity and e-mail/ICS attendee fields do not pass. Mail-only selections remain `queued_blocked_access` until an exact Calendar event is independently verified or authorized space membership is independently proven. Do not auto-send an invitation, claim access from the client's e-mail alone, or bypass a host's waiting room.
12. **People in the lobby** — Unknown or unexpected lobby entrants are not automatically admitted or rejected. Present identity/context to the actual host. Admit/deny remains a human-host decision unless a future supported, authenticated, explicitly authorized host control is proven.
13. **Consent and transparency** — AI identity and capture/transcription disclosure must be clear. Capture starts only after required consent and platform permission. Denial, ambiguity or withdrawal stops capture and purges buffered evidence. The system must not conceal AI identity or use browser fingerprint/captcha evasion.
14. **Speech limitation** — Participant-facing speech remains disabled. The existing ChatGPT Go authorization path is not approved for third-party-triggered inference, and live duplex/Meet audio are not accepted end-to-end. A future conversational mode requires new provider authorization, policy review, tested media routing, deterministic authority gates and a superseding ADR.
15. **Reports** — Generate private, evidence-linked founder reports. Draft action items and email follow-ups may be prepared locally, but are never sent automatically.
16. **Runtime** — Local Mac only. A local dashboard binds to loopback. Monitoring pauses safely during shutdown/sleep; next wake/login run catches up. Phone control and cloud runtime are deferred.

## Consequences

- A very large mailbox may require several hourly batches for its first backfill. Dashboard backlog must be visible; never claim initial indexing complete until all UIDs through the captured high-water mark are processed.
- IMAP Sent special-use metadata is optional under RFC 6154; name fallbacks are a compatibility mechanism, not proof. If folder classification is ambiguous, stop and expose the issue.
- UID cursors detect new messages but not edits to already indexed messages. A periodic bounded reconciliation of recent messages should detect reschedules/changed content without repeatedly downloading the entire historical mailbox.
- Calendar and mail data must remain partitioned by client/event. Similar names/subjects are not sufficient to merge threads.
- Attendance automation is not released until authenticated browser identity, Vexa local readiness, host admission/access, disclosure and consent gates pass on the actual Mac.
- CAPTURE_ONLY means the representative cannot converse or make decisions in live calls. Never describe it as a fully autonomous speaking employee.

## Acceptance criteria

- Folder discovery returns Inbox and the actual Sent folder; tests cover special-use and fallback cases.
- First backfill processes all existing UIDs in bounded batches, persists UIDVALIDITY/cursors and resumes after interruption without duplicates.
- Every scheduled hourly run is idempotent and only advances the cursor after the message batch has been parsed and metadata persisted.
- Message content and attachment text are not persisted in the mailbox index or emitted in logs.
- ICS/timezone parsing, deduplication, cancellation/reschedule, iCalUID plus exact-occurrence Calendar correlation, actual Inbox/Sent provenance and ambiguous-candidate states are covered by tests.
- Dashboard shows every indexed message's folder, sender/recipients, date, subject, attachment metadata and meeting-candidate status; it exposes scan health and backlog.
- Delegation UI supports exact Calendar occurrences and complete mail-only invitations with `WITH_FOUNDER` and `ON_BEHALF`; mail-only selection requires full timezone-aware start/end and canonical Meet URL but always records `queued_blocked_access`. Exact iCalUID/start/end matches must use Calendar; same-UID/time mismatch and ambiguous matches are blocked. Calendar attendees pass only with `responseStatus=accepted`; organizers pass as event owner. No event joins without current explicit delegation and all platform/consent/runtime gates.
- No automated email or calendar invitation is sent.
- Any failed identity/access/consent/runtime gate prevents joining and is visible in the dashboard.

## References

- IMAP LIST special-use mailboxes (RFC 6154): https://www.rfc-editor.org/rfc/rfc6154.html
- Hostinger IMAP settings: https://www.hostinger.com/support/1575756-how-to-get-email-account-configuration-details-for-hostinger-email/
- Google Calendar incremental sync: https://developers.google.com/workspace/calendar/api/guides/sync


## Final access preflight clarification

Calendar organizer ownership or a Calendar attendee response of `accepted` is the only currently implemented invitation-based access preflight. `needsAction`, `tentative`, `declined`, missing response status, display-name similarity and plain e-mail address strings do not pass. E-mail/ICS organizer and attendee fields are untrusted message content and cannot prove Meet admission. Mail-only attendance selection records a founder instruction but remains `queued_blocked_access` until the exact event is independently present in verified Google Calendar or an authorized meeting-space membership is verified. Same-iCalUID exact occurrences are selected via Calendar; mismatches and ambiguous occurrences are blocked.
