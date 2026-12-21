# Product Requirements Document

## Product summary
Quantum-AI is a founder-controlled AI business representative for Paragonel Technologies Pvt. Ltd. It locally monitors the selected Google Calendar and explicitly connected client mailboxes, prepares event-specific context, and joins only an exact existing meeting occurrence explicitly delegated by the founder. It uses the verified Google account identity selected by the founder and remains transparent about being AI. It must disclose its AI identity, use approved context, ask adaptive questions, speak within delegated authority, hand over to the founder, and create a private evidence-based report.

## Role and experience expectations
- Be a transparent AI representative, never impersonate a human or the founder.
- Sound concise, calm, professional and conversational: listen fully, acknowledge accurately, ask one focused question at a time, paraphrase important points, invite correction and avoid long monologues.
- Adapt playbook to client discovery, technical/project, candidate, investor/partner/vendor and customer-escalation meetings.
- Distinguish verified fact, participant assertion, hypothesis, inference, decision, request and commitment.
- Mark uncertain speaker attribution/transcription and ask for repetition rather than guessing.
- Stop speech on barge-in; do not talk over participants. Acoustic interruption and echo cancellation require real media tests.
- Use only founder-approved facts. Never invent traction, customers, funding, pricing, team capacity, delivery dates, credentials, production readiness or guarantees.
- Escalate legal, financial, commercial, security, hiring and high-impact decisions to the founder.
- Natural behavior must never conceal AI identity or recording/transcription.

## Actors
- Founder/principal: delegates one meeting, grants bounded authority, reviews reports and approves consequential actions.
- Quantum-AI: transparent AI representative, not a human, legal officer, employee or autonomous signatory.
- Participants: receive disclosure and consent notice.
- Operator: configures runtime, secrets, retention, observability and deployment.

## Functional requirements
- FR-01 Monitor the founder-selected Google Calendar continuously while the Mac service is available; monitoring does not authorize attendance. Join only one exact existing event occurrence explicitly delegated by the founder; delegation is scoped, expires and can be revoked.
- FR-02 Resolve platform, event, time zone, attendees and URL unambiguously.
- FR-03 Prepare using least-privilege approved business context.
- FR-04 AI identity and consent gate before capture/active participation.
- FR-05 Platform adapter supports join, lobby, participants, leave and reconnect.
- FR-06 Live audio capture/output with verified media routing.
- FR-07 Streaming transcription with timestamps, speaker identity and confidence where available.
- FR-08 Only officially authorized ChatGPT Go plan usage; no alternative model.
- FR-09 Conversational response policy, turn-taking, discovery and grounded answers.
- FR-10 Barge-in stops current speech; acoustic echo protection and duplicate prevention.
- FR-11 Distinguish facts, hypotheses, requests, commitments and open questions.
- FR-12 Founder joins → concise handover, then defer to founder.
- FR-13 Deterministic guardrails for commercial/legal/financial/hiring commitments.
- FR-14 Consent withdrawal, network failure, model limit or uncertain transcript triggers safe stop/fallback.
- FR-15 Leave meeting and create private report.
- FR-16 Append-only audit events for delegation, consent, join, speech, approvals and report access.
- FR-17 Founder-approved, versioned business context with provenance.
- FR-18 Redact and separate founder-only vs client-safe information.
- FR-19 Founder can inspect/correct extracted decisions before external use.
- FR-20 Never create/schedule/reschedule/cancel Calendar events or automatically send email/replies/forwards/invitations/reminders. The founder sends email and invitations manually; reports remain private.
- FR-21 Normalized transcript evidence ingestion is consent-gated, bounded, deduplicated and in-memory by default; speaker labels require explicit mapping.
- FR-22 Consent withdrawal immediately disables capture and purges the in-memory evidence buffer.
- FR-23 Meeting reports must link claims to evidence references and clearly label unverified statements.
- FR-24 Vexa transcript adapters must validate platform/meeting identity, ingest only finalized segments after active consent, deduplicate repeated snapshots, anchor relative timestamps to an explicit timezone-aware meeting start, and mark diarization labels as unverified.
- FR-25 Audio adapters must validate PCM framing and expose configurable VAD start/continue/end events; acoustic echo cancellation must use an aligned far-end playback reference and freeze adaptation during likely double-talk. DSP primitives are not production-ready until tested on the target live media route.
- FR-26 Founder presence must be established from authenticated platform identity signals (exact signed-in Google user resource ID and active participant session), never display-name matching, transcript labels or voiceprints; require consecutive observations and fail to UNKNOWN on malformed/stale data.
- FR-27 A duplex audio adapter must process aligned microphone and far-end PCM frames through echo cancellation before VAD, cancel active speech on a speech-start event, and force-stop on cancellation failure. Device capture/output and real-room AEC validation are separate acceptance gates.

- FR-69 (Participant identity and naming) During a consented meeting, Quantum-AI must associate a diarization speaker cluster with a participant name only through an authenticated platform participant resource or explicit founder confirmation. Display names, email text, voiceprints, accent, appearance and transcript self-claims are not identity proof. Unmapped speakers remain “Unverified speaker”.
- FR-70 (Consistent participant context) A verified participant label must be used consistently in Quantum-AI's participant context, transcript evidence, meeting notes, founder report and dashboard. The system must preserve the underlying participant resource reference and attribution basis; it must not claim control over Google Meet's native UI labels.
- FR-71 (Meeting-local time awareness) Any authorized greeting or time-sensitive conversational wording must use the current clock converted to the exact meeting's IANA timezone, not the host machine's implicit timezone or a hardcoded time. Missing/invalid timezone or clock data must fall back to neutral wording.
- FR-72 (Natural turn-taking and address) When participant-facing interaction is authorized, use verified names sparingly, acknowledge the actual contribution, ask one relevant follow-up at a time, avoid repetitive greetings and do not speak over participants. Uncertain attribution, overlap, low confidence, absent consent or loss of authorization must suppress speech and request clarification or safely stop. These behaviors remain disabled in CAPTURE_ONLY and require the existing FULL_DELEGATION and official inference-entitlement gates.
- FR-73 (Single Quantum-AI application boundary) All founder-facing workflows and product capabilities must be delivered through the existing Quantum-AI application and its primary responsive dashboard. Do not require or create a separate user-facing recorder, meeting client, companion app, or replacement application to satisfy a Quantum-AI requirement. Internal implementation components (for example, a signed native host, XPC broker, or container worker) are permitted only as components of the same Quantum-AI product/package and must not create a second product experience or separate setup burden. Existing user data and optional experiments must be preserved; they must not be made mandatory product dependencies.

## Non-functional requirements

### Reliability
- NFR-REL-01 Fail closed on missing permission, consent, authority or official entitlement.

### Privacy
- NFR-PRIV-01 Enforce least privilege, minimal retention and deletion for private mailbox, participant, transcript and report data.

### Security
- NFR-SEC-01 Derive local caller identity from an OS-authenticated channel; loopback binding and caller-supplied Host/Origin headers are not caller authentication.
- NFR-SEC-02 Enumerate every protected dashboard route and resource. No protected operation may remain directly reachable through unauthenticated loopback HTTP or a legacy fallback path.
- NFR-SEC-03 Authorize each protected request with a short-lived, one-use proof bound to the exact HTTP method, raw request target/query and exact body bytes. Verify signature, timestamp/freshness, nonce uniqueness and key generation; reject altered, expired, replayed, revoked and unverifiable proofs.
- NFR-SEC-04 Keep signing private keys and macOS Keychain operations inside the trusted native Quantum-AI host/broker. Do not persist reusable bearer tokens or secrets in ordinary files, browser storage, .env, container environments, logs, reports or Git.
- NFR-SEC-05 Protect sensitive local data against unrelated same-UID applications using a verified OS data boundary (selected direction: macOS 15+ App Group container SIP). Founder-Mac acceptance must demonstrate that an unrelated app denied access cannot read or modify protected data. If the required signing/entitlement mechanism is unavailable at zero incremental cost, stop before data migration.
- NFR-SEC-06 Treat Docker ports, daemon/socket access, container identities, volume mounts and host IPC as part of the threat model. Workers must not receive Docker socket access, Keychain credentials or protected App Group data.
- NFR-SEC-07 Preserve all existing user data, databases, reports, credentials, browser profiles, model assets and Docker volumes. Any future data-boundary migration must be copy-and-verify, reversible, and must retain originals until founder-Mac acceptance is complete.
- NFR-SEC-08 Test signature mismatch, route/body tampering, replay, revocation/key rotation, process restart, app upgrade, broker failure/crash and recovery. Failure must leave protected operations inaccessible.
- NFR-SEC-09 Keep the existing responsive Quantum-AI dashboard as the only founder-facing product surface; all native host, XPC and worker components are internal parts of that same Quantum-AI application/package.
- NFR-SEC-10 Validate the signed package, entitlements, Keychain ACL, restart/recovery and protected data access on the founder's exact macOS release and exact release build. CI-only/ad-hoc signing is not production acceptance.
- NFR-SEC-11 Do not expose LAN, public, tunnel or remote dashboard endpoints until local caller isolation and independent remote identity/command authorization are accepted.
- NFR-SEC-12 State residual risk precisely: the selected boundary does not guarantee protection against macOS administrator/root, kernel compromise, fully compromised Quantum-AI host code, or user-approved access by a hostile app.

### Observability
- NFR-OBS-01 Use redacted logs, correlation identifiers and privacy-minimized audit events; never log request signatures, secret material or mailbox/report content.

### Maintainability
- NFR-MAINT-01 Keep security policy independent from platform adapters, use typed contracts, pinned dependencies and versioned ADRs.

### Cost
- NFR-COST-01 Incremental operating and implementation cost remains ₹0; no paid entitlement, managed provider or bypass is introduced without an explicit product decision.

### Accessibility
- NFR-ACC-01 Accessibility and multilingual behavior are acceptance-tested on the actual supported product UI before being claimed.
Reliability: fail closed on missing permission/consent/authority/entitlement. Privacy: least privilege, minimal retention, deletion. Security: tenant isolation, secrets hygiene, injection resistance. Observability: redacted logs, trace IDs, audit events. Maintainability: adapter ports, typed contracts, pinned dependencies, ADRs. Cost: zero incremental monetary spend. Accessibility: multilingual support only after actual tests.

## Product truth
Never fabricate clients, logos, testimonials, revenue, funding, staffing, credentials, certifications, product readiness, security claims, price, delivery dates or guarantees. Classify every capability as verified production, implemented-but-unvalidated, prototype, planned or unavailable.

## Out of scope
Calendar-wide auto-attendance; meeting creation or invites; auto-sent follow-up until separately authorized; phone/cloud runtime in this phase; contract signing; accepting offers; refunds; changing legal terms; final hiring decisions; covert recording; human impersonation; general-purpose model serving; any second/local model or paid service.

## Acceptance
All critical quality gates must pass on the exact deployment configuration. No severity-1/2 security/privacy issue may remain. Founder must explicitly approve client pilot.


## Capture-only operation (ADR-0017)
- FR-31 Quantum-AI may join a specifically delegated meeting in CAPTURE_ONLY mode when platform permission, AI disclosure, participant consent, active consent, approved media routes and zero-cost policy pass, even when ChatGPT Go inference is not authorized.
- FR-32 CAPTURE_ONLY mode must not trigger any model inference, AI speech, participant response, autonomous action or commitment. It may only capture/transcribe with consent and produce a founder-reviewed evidence report.
- FR-33 FULL_DELEGATION and LATE_ARRIVAL_COVER modes continue to require verified, officially authorized ChatGPT Go inference before join/speech behavior.


## Foreground capture workflow (ADR-0018)
- FR-34 Provide an explicit foreground capture command requiring operator attestation of disclosure, participant consent and local zero-cost STT before joining one existing meeting.
- FR-35 Capture command must use CAPTURE_ONLY, stop remote capture on operator interrupt or any consent/runtime/poll failure, and export only a private founder-review report.
- FR-36 Capture command must not schedule/invite, invoke a model, speak, respond to participants, make commitments or share reports.


## Local audio host (ADR-0019)
- FR-37 Provide optional macOS microphone capture and PCM speaker playback with explicit device selection and no automatic device activation.
- FR-38 Provide offline macOS TTS using built-in system tools. Local playback is not Google Meet injection without a separately verified loopback route.
- FR-39 Do not claim speaker diarization from a mixed microphone channel. Speaker attribution requires a validated source-separated provider and must remain unverified otherwise.

## Audit persistence
- FR-40 Persist privacy-minimized audit events in append-only, hash-chained form; never include raw audio, transcript content, credentials or unnecessary personal data. Detect tampering and fail closed on an invalid ledger.


## Local monitoring and identity requirements (ADR-0023)

- FR-41 Google Calendar for `mailtoprabhat72@gmail.com` is the canonical schedule source. Read-only incremental synchronization must preserve event/recurrence identity, timezone, organizer, attendees and response state; process updates/cancellations/deletions idempotently and recover from expired sync tokens.
- FR-42 Hostinger `contact@prabhat.online` is the primary client correspondence source and remains read-only. Gmail for `mailtoprabhat72@gmail.com` is optional, explicitly enabled, read-only context enrichment only. Mail content and attachments never authorize a join or override Calendar.
- FR-43 Verify the Google OAuth account's stable subject and exact email before accepting credentials; expected email is `mailtoprabhat72@gmail.com`. The authenticated Vexa browser session must independently prove the same identity before each join; no guest fallback.
- FR-44 Continuous monitoring may prepare event summaries, but every join requires a founder action selecting one exact event occurrence. Cancellation, reschedule, changed link, account mismatch or revoked delegation invalidates the join authorization.
- FR-45 Provide a Mac-local control surface for connector health, sync freshness, upcoming events, event-specific context, eligibility, explicit delegate/revoke/stop, consent and capture status. No phone/cloud runtime in this phase.
- FR-46 Unexpected or unrecognized lobby entrants must be presented to the actual host for a human decision. Admission is permitted only through a documented supported platform control, authenticated host authority and explicit host decision; invitation/name matching alone is insufficient.
- FR-47 Hostinger/Gmail context must be compartmentalized by mailbox, client and event; attachment extraction is bounded and local. No raw mail/attachment upload to external models/services by default.
- FR-48 Outbound email and calendar mutations remain disabled until a separate explicit authorization decision defines permitted message classes, recipients, approval, sending identity, audit, idempotency and failure handling.


## Hourly mailbox monitoring and dashboard requirements (ADR-0024)

- FR-49 Scan Hostinger `contact@prabhat.online` Inbox and server-identified Sent special-use folder. Read-only IMAP access only; automatic email sending, replying, forwarding, invitation creation or mailbox mutation are prohibited.
- FR-50 Perform a complete bounded first-run UID backfill for both folders; persist separate cursors keyed by folder and UIDVALIDITY; resume safely after interruptions and restart the folder backfill if UIDVALIDITY changes. Display remaining backlog.
- FR-51 Run a local Mac monitor at login and every 60 minutes while awake. Catch up after sleep/offline periods. Persist only message metadata and attachment metadata, never raw email bodies or attachment text in the mailbox index.
- FR-52 Parse supported ICS, explicit timezone-aware meeting details and canonical Google Meet links; correlate email candidates with Google Calendar events. Mail-only proposals must remain visibly unconfirmed until matched to Calendar or explicitly confirmed by the founder.
- FR-53 Provide a loopback-only dashboard with Overview, Inbox, Sent, Meeting Pipeline, Upcoming Schedule, Attendance Queue, Reports and System Health; display scan health, last scan, indexed counts, backlog, event provenance, timezone, link, status, conflicts and join blockers.
- FR-54 Support explicit per-event attendance modes `WITH_FOUNDER` and `ON_BEHALF`. Delegation is bounded, expiring and revocable. No email, Calendar event or invite automatically grants attendance permission.
- FR-55 Current runtime remains CAPTURE_ONLY for both modes: no participant-facing speech, answers, negotiation or commitments. Participant-facing speech requires separate official provider authorization and live audio acceptance.
- FR-56 Unexpected lobby entrants remain under human host control; invitation/name matching alone never authorizes Quantum-AI to admit a person.
- FR-57 The dashboard must clearly separate Google Calendar-confirmed meetings from email-derived proposals/candidates and must show which mail message/folder supplied the evidence.


## Authenticated Vexa browser compliance gate (ADR-0025)

- FR-58 Authenticated joining must use a founder-provisioned persistent Vexa browser profile belonging to `mailtoprabhat72@gmail.com`; missing, mismatched or unverified profile means no join and no guest fallback.
- FR-59 Browser identity must be tied to the Google OAuth identity through a supported stable signal. A successful OAuth connection or display-name match alone is insufficient.
- FR-60 No anti-detection plugin, browser fingerprint spoofing, CAPTCHA evasion, fake-media injection, or concealment of AI identity may be used. If the supported join flow cannot work without them, authenticated joining remains blocked.
- FR-61 The local profile store must be zero-cost, host-protected, secret-safe, and restored before each bot run; session write-back must not weaken or overwrite unrelated user browser data.
- FR-62 Do not start capture until AI identity disclosure, required participant consent, platform permission and local STT readiness pass. Current runtime remains CAPTURE_ONLY.
- FR-63 Lobby admission requires explicit approval from the actual host identified by a supported authenticated platform signal. Invitation membership, display-name similarity, or another attendee's vouch is insufficient.


## Mail-only meeting attendance selection (ADR-0024 extension)

- FR-64 The Attendance Queue may present a complete mail-only Inbox/Sent invitation as a separate source from Calendar. The founder may explicitly select that exact invitation and choose `WITH_FOUNDER` or `ON_BEHALF`; this is an explicit founder confirmation for one attendance intent, not automatic authority from the email and not a Calendar mutation.
- FR-65 A mail-only invitation can be delegated only when its parsed event has a timezone-aware start, timezone-aware end, valid canonical Google Meet URL and stable source mailbox/folder/message UID. The source invitation must be revalidated before any future join. Missing or changed fields block or invalidate the intent.
- FR-66 For Calendar events, the join identity `mailtoprabhat72@gmail.com` must be the organizer or an attendee whose Google Calendar `responseStatus` is `accepted`, or have separately verified authorized meeting-space membership. `needsAction`, `tentative`, `declined`, missing response state and display-name similarity are not sufficient. An e-mail/ICS attendee field is untrusted context and never proves Meet access; a mail-only attendance intent remains `queued_blocked_access` until the exact event is independently present in verified Google Calendar or authorized membership is independently proven. No automatic invitations or host-admission bypass.
- FR-67 The mail message viewer fetches only the exact indexed folder/UID using read-only `BODY.PEEK` after verifying the stored UIDVALIDITY still matches the live folder. Body and extracted attachment text are returned on demand and never written to the mailbox metadata index.
- FR-68 Attendance Queue controls only create/revoke local attendance-intent records. Mail-only records remain blocked from joining because mail headers/ICS cannot prove platform access. Same-iCalUID exact Calendar matches must use the Calendar event queue; same-iCalUID/different-time and ambiguous matches are blocked. The queue never starts a Vexa bot until authenticated browser identity, source-event revalidation, accepted/invited access, disclosure, consent and local runtime gates have passed.


## Authenticated Google Meet browser requirements (ADR-0025)

- FR-42 Authenticated Vexa bots must use only the upstream-supported Compose deployment surface pinned to an exact reviewed revision. Vexa Lite must fail closed for authenticated mode.
- FR-43 Browser session provisioning must be explicitly human-controlled in a dedicated profile. No guest fallback, Chrome cookie import, silent account switching or reuse of unrelated browser profiles.
- FR-44 The Vexa browser identity must be bound to the exact verified Google OIDC subject and email in the same provisioning browser context, then revalidated before every join. Missing, expired, revoked, replaced or mismatched proof blocks bot creation.
- FR-45 Authenticated userdata storage must use dedicated credentials scoped to one userdata prefix. Storage initialization must prove own-prefix read/write and deny access to recordings and all other prefixes. Root/admin credentials must never be reused by the bot.
- FR-46 Browser automation must remain transparent: no stealth plugins, fingerprint spoofing, automation masking, fake media, permission bypass, autoplay bypass or OS-level humanized input intended to defeat platform checks. Use ordinary browser interactions only; platform rejection is a hard failure.
- FR-47 Quantum-AI may issue an authenticated bot request only after deployment, storage, identity, browser-compliance, exact delegation, disclosure, consent, local STT and zero-cost gates all pass. No anonymous fallback.
- FR-48 A browser identity/session may be used by at most one concurrent bot. Session restore and write-back failures must be surfaced as typed terminal failures.

## Controlled identifier normalization decision (2026-12-15)

- Preserve legacy FR-42–FR-48 numbers exactly as authored; all references must use the context labels `ADR-0023 — Mail/Calendar` or `ADR-0025 — Authenticated Vexa browser`.
- No implicit numeric remapping is performed because existing issues/ADRs/tests may refer to the old numbers.
- FR-28–FR-30 are recorded as reserved gaps. They must not be populated without an approved product decision identifying the missing source requirements.
- FR-69–FR-72 are the new participant-intelligence requirements, with source text retained in the PRD and traceability matrix.
- All new status and roadmap references to FR-42–FR-48 must include their section context. Existing historical references are preserved and cross-referenced here.

## Requirement identifier integrity note (2026-12-14)

The initial PRD uses FR-42 through FR-48 more than once with different meanings: once in the ADR-0023 local monitoring section and again in the later authenticated Google Meet browser requirements section. FR-28 through FR-30 are absent from the current functional requirement sequence. The non-functional requirements are intentionally listed without stable NFR identifiers in this version.

This is a traceability defect. Until a controlled PRD revision is approved, references to FR-42–FR-48 must include their section heading/context, not just the identifier. Do not silently renumber, delete or reinterpret any requirement. The grouped audit is in `docs/requirements/TRACEABILITY_MATRIX.md`.
