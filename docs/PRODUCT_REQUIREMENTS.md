# Product Requirements Document

## Product summary
Quantum-AI is a founder-delegated AI business representative for Paragonel Technologies Pvt. Ltd. It prepares for, joins, participates in, and reports on one specifically delegated meeting when the founder is busy, unavailable or joining late. It must disclose its AI identity, use approved context, ask adaptive questions, speak within delegated authority, hand over to the founder, and create a private evidence-based report.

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
- FR-01 One explicitly delegated, existing meeting; delegation is scoped, expires and can be revoked.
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
- FR-20 Never create/schedule/reschedule/cancel meetings, send invitations or auto-send follow-ups.
- FR-21 Normalized transcript evidence ingestion is consent-gated, bounded, deduplicated and in-memory by default; speaker labels require explicit mapping.
- FR-22 Consent withdrawal immediately disables capture and purges the in-memory evidence buffer.
- FR-23 Meeting reports must link claims to evidence references and clearly label unverified statements.\n- FR-24 Vexa transcript adapters must validate platform/meeting identity, ingest only finalized segments after active consent, deduplicate repeated snapshots, anchor relative timestamps to an explicit timezone-aware meeting start, and mark diarization labels as unverified.\n- FR-25 Audio adapters must validate PCM framing and expose configurable VAD start/continue/end events; acoustic echo cancellation must use an aligned far-end playback reference and freeze adaptation during likely double-talk. DSP primitives are not production-ready until tested on the target live media route.\n- FR-26 Founder presence must be established from authenticated platform identity signals (exact signed-in Google user resource ID and active participant session), never display-name matching, transcript labels or voiceprints; require consecutive observations and fail to UNKNOWN on malformed/stale data.\n- FR-27 A duplex audio adapter must process aligned microphone and far-end PCM frames through echo cancellation before VAD, cancel active speech on a speech-start event, and force-stop on cancellation failure. Device capture/output and real-room AEC validation are separate acceptance gates.

## Non-functional requirements
Reliability: fail closed on missing permission/consent/authority/entitlement. Privacy: least privilege, minimal retention, deletion. Security: tenant isolation, secrets hygiene, injection resistance. Observability: redacted logs, trace IDs, audit events. Maintainability: adapter ports, typed contracts, pinned dependencies, ADRs. Cost: zero incremental monetary spend. Accessibility: multilingual support only after actual tests.

## Product truth
Never fabricate clients, logos, testimonials, revenue, funding, staffing, credentials, certifications, product readiness, security claims, price, delivery dates or guarantees. Classify every capability as verified production, implemented-but-unvalidated, prototype, planned or unavailable.

## Out of scope
Calendar-wide auto-attendance; meeting creation or invites; auto-sent follow-up; contract signing; accepting offers; refunds; changing legal terms; final hiring decisions; covert recording; human impersonation; general-purpose model serving; any second/local model or paid service.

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


## Local audio adapter (ADR-0019)
- FR-37 Provide an optional macOS audio backend for explicit microphone frame capture and PCM speaker playback, with device enumeration and a host-controlled stop callback. Audio support must remain an optional dependency and must not activate microphone access automatically.
- FR-38 Provide offline macOS TTS through the built-in system speech engine. Speech output must remain an explicit operator action; local playback is not considered Google Meet injection unless a separately configured and verified loopback route is used.
- FR-39 Do not claim speaker diarization from a mixed microphone channel. Speaker attribution must remain unverified unless the transcription/media source supplies separately validated speaker tracks or attribution evidence.
