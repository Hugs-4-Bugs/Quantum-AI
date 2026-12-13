# ADR-0023: Dual-mailbox monitoring, canonical Google Calendar, and authenticated representative identity

- Status: ACCEPTED FOR IMPLEMENTATION; outbound email/invitation authority remains UNRESOLVED and DISABLED
- Date: 2026-12-13
- Supersedes: ADR-0003 only for event discovery/delegation mechanics; all consent, authority, and fail-closed controls remain.
- Scope: Mac-only, zero incremental spend, existing Google account and existing Hostinger mailbox.

## Context

The founder has no separate Paragonel Google Workspace identity for Quantum-AI. The selected Google identity is the existing account `mailtoprabhat72@gmail.com`. The client-facing mailbox remains `contact@prabhat.online` on Hostinger. Google Calendar under the selected Google account is the canonical source of meeting schedule and event state. The Hostinger mailbox is the canonical client correspondence source; Gmail under the Google account may provide additional context and attachments but must not override Calendar event truth.

The previous email-driven scheduler treated Hostinger invitations as the schedule and required per-event approval. That is not the requested operating model. The founder wants to explicitly delegate a meeting from a local Mac control surface, with continuous local monitoring and no per-meeting CLI URL entry. A blanket policy to join every calendar event is not authorized.

## Decisions

1. **Google identity** — OAuth must verify the signed-in account's stable OIDC subject and email and fail closed unless the verified email exactly matches `mailtoprabhat72@gmail.com`. The same identity must be used by the authenticated Vexa browser profile. No guest fallback and no silent account switching.
2. **Calendar authority** — Google Calendar is the canonical schedule. Use read-only, least-privilege event access and incremental sync with durable sync token, cancellation/reschedule handling, recurrence-instance identity, timezone-aware times, and full resync on invalid/expired sync token. Email content and ICS attachments are enrichment/discovery hints only and cannot override Calendar.
3. **Mailbox separation** — Hostinger `contact@prabhat.online` is the primary client correspondence source and remains read-only. Google Gmail for `mailtoprabhat72@gmail.com` is optional context enrichment only and must be explicitly connected, read-only, bounded and filtered to relevant business conversations. Never merge message bodies across clients or treat either mailbox as authority to join.
4. **Delegation** — Continuous monitoring may prepare upcoming event summaries, but a meeting may join only after an explicit founder action that selects a specific existing Calendar event. Delegation is per event occurrence, time-bounded, revocable, and invalidated by cancellation, reschedule, changed Meet link, identity mismatch, or changed attendee/access state. No calendar-wide auto-join or email-triggered join.
5. **Authenticated browser** — Use Vexa's supported authenticated Google Meet path with a protected persistent browser session provisioned by an explicit user login. Verify the actual account identity before joining. If signed out, account mismatched, session invalid, or platform flow changes, stop; never fall back to guest mode. The browser session is not a substitute for invitation/access permission.
6. **Admission and participant handling** — Quantum-AI cannot grant a person access merely because their name appears in an invitation. Unknown or unexpected lobby entrants are held for a decision by the actual meeting host. Quantum-AI may relay the entrant's displayed identity and ask the host; it may click Admit only if a documented supported platform control, authenticated host authority, and an explicit host decision are all verified. Otherwise the human host admits/denies. No automatic allowlist based solely on an invitee's name.
7. **Consent and transparency** — AI identity and recording/transcription disclosure must be clear. Capture starts only after required participant consent and platform permission. Consent denial, ambiguity, or withdrawal stops capture and active participation. CAPTURE_ONLY remains the available safe mode while Go inference permission is blocked.
8. **Runtime** — First release is a local macOS service/agent with a local control surface and launch-at-login option, not cloud hosted. Monitoring pauses safely when the Mac sleeps, shuts down, loses network, or required services are unavailable. Phone control and cloud deployment are deferred.
9. **Outbound side effects** — This ADR does not authorize sending email, replying/forwarding, creating/updating/cancelling calendar events, or sending invitations. Draft-only remains the default. Any outbound capability requires a separate explicit scope decision, recipient/approval policy, idempotency, audit and safe rollback design. No implementation may send while that decision is unresolved.
10. **Cost and model** — No incremental spend; Mac-only. ChatGPT Go remains the only intended reasoning model, subject to official plan-usage eligibility and provider permission. No model call or participant-facing speech until those gates pass.

## Consequences

- OAuth scopes and Google verification requirements must be reviewed before enabling Gmail/Calendar access. Gmail read-only is a restricted scope; storing/transmitting restricted data may trigger Google verification/security assessment requirements. Prefer local-only processing and minimal metadata, but do not assume local processing removes all consent or verification obligations.
- Calendar incremental sync must handle missed push notifications by periodic history/sync-token reconciliation. For the first Mac-only version, bounded polling is acceptable and avoids requiring Pub/Sub infrastructure.
- Existing Hostinger IMAP reader remains read-only. Its invitation parser must no longer be treated as canonical schedule.
- Existing guest-entry overlay is not the intended authenticated identity path. Keep it only as a legacy compatibility path; production configuration must explicitly set authenticated join and validate the session identity.
- The currently observed Vexa version includes browser fingerprint/stealth modifications. Do not enable anti-detection, CAPTCHA evasion, or identity concealment. Complete vendor/policy review and remove/disable evasion behavior before any client pilot.
- The account is a personal Gmail identity, not a dedicated corporate representative identity. Participant lists may display the founder's personal account. The app must disclose that Quantum-AI is acting under authorization and must never claim the account holder is the AI or that the AI is a separate Workspace user.

## Acceptance criteria

- OAuth login proves exact email and stable subject; wrong Google account is rejected before credentials are accepted for production use.
- Calendar sync is read-only, idempotent, timezone-safe, recurrence-aware, cancellation-aware and resilient to expired sync tokens.
- Hostinger and Gmail contexts remain isolated by mailbox, client and event; all attachments are bounded and processed locally.
- No email or calendar content can create a delegation.
- Only an explicitly selected event occurrence can transition to an authorized join state.
- Authenticated browser account is independently verified before each join; no guest fallback.
- A lobby entrant decision is never inferred from name similarity or invitation membership alone.
- All external side effects are disabled unless separately authorized.
- Unit, integration-contract, failure-path and security tests pass; live Mac/Google/Vexa acceptance is reported separately and is not claimed by CI.

## References

- Google Calendar API incremental sync: https://developers.google.com/workspace/calendar/api/guides/sync
- Google Gmail API push notifications: https://developers.google.com/gmail/api/guides/push
- Google Gmail sync: https://developers.google.com/gmail/api/guides/sync
- Google API Services User Data Policy: https://developers.google.com/terms/api-services-user-data-policy
- Vexa authenticated Google Meet join implementation: pinned upstream v0.12.28 source reviewed during this decision.
