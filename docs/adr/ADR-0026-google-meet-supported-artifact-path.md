# ADR-0026: Retire browser-evasion-dependent Meet capture and prioritize supported Meet artifacts

- Status: ACCEPTED — founder-approved architecture direction; post-meeting artifact adapter implementation and live acceptance remain incomplete
- Date: 2026-12-17
- Supersedes: the browser-profile provisioning execution plan in ADR-0025 where it assumes browser login can be made reliable through the current Vexa automation path
- Retains: ADR-0025's no-evasion, no-guest-fallback, explicit delegation, disclosure, consent, CAPTURE_ONLY and fail-closed requirements

## Acceptance record\n\nThe founder accepted this direction in the 2026-12-15 project conversation: stop forcing Google's rejected automated sign-in, preserve existing Vexa/Docker state, and prioritize the supported Meet transcript-artifact workflow. This acceptance covers the architecture direction only; it does not mark the artifact adapter, live capture, meeting join or product acceptance as complete.\n\n## Context and evidence

1. The founder's real Vexa provisioning attempt reached Google's sign-in page in Chromium controlled by automated test software. Google rejected the sign-in with "This browser or app may not be secure." The user-visible browser error is evidence that this route is rejected, not evidence of a missing executable, bad cache, Docker failure or network timeout.
2. The Quantum-AI README and ADR-0025 already identify upstream Vexa v0.12.28 browser anti-detection/fingerprint-spoofing behavior as incompatible with company use. The transparent patch correctly removes those behaviors and must remain in place. Do not restore stealth, spoofing, automation masking, fake media, permission bypasses, cookie copying or CAPTCHA/security workarounds.
3. Google's official Meet Media API documentation and Workspace release notes state that the Meet Media API Developer Preview is discontinued, new signups are closed, and endpoints are scheduled to be permanently shut down on 2027-01-15. It is not a viable new production integration as of this ADR.
4. Google's generally available Meet REST API supports meeting-space management, conference and participant metadata, events, and post-conference artifacts including recordings, transcripts and transcript entries. It is not a general live audio/video bot-join or live media-streaming API.
5. Quantum-AI's existing Google OAuth grant includes `meetings.space.readonly` and read-only Calendar access. It does not grant the deprecated restricted real-time media scopes, and those scopes must not be added in an attempt to revive the discontinued Media API.
6. The current product's Vexa capture path and its Google browser profile are separate from OAuth API authorization. A successful OAuth identity check does not create a browser session or prove that a bot can join a Meet.

## Decision

1. Stop running and stop expanding the current automated Chromium Google sign-in/profile-provisioning path. Mark the authenticated Vexa browser-profile path BLOCKED by platform rejection. Do not keep changing timeouts, browser cache locations, launch flags or browser fingerprints to force it through.
2. Keep the transparent Playwright patch and all anti-evasion regression checks. Never reintroduce stealth/fingerprint manipulation or any behavior intended to defeat Google's browser security controls.
3. Do not adopt Google Meet Media API: it is closed to new signups and has a published 2027-01-15 shutdown date.
4. Prioritize a supported post-meeting artifact adapter using the generally available Meet REST API:
   - Resolve the exact founder-delegated Calendar occurrence and meeting-space identity.
   - Discover the corresponding conference record after the meeting.
   - Retrieve only available transcript/transcript-entry artifacts and participant metadata permitted by the approved OAuth identity.
   - Preserve source timestamps, participant identity type, pagination, API provenance and the 30-day transcript-entry availability limit.
   - Feed completed, source-backed transcript entries into the existing evidence pipeline; do not fabricate real-time status or claim a live transcript.
   - Keep all outputs founder-private, locally stored, consent-aware and manually reviewed.
5. Keep Vexa + local Whisper as a separate, optional live-capture candidate only if a supported, ordinary, non-evasive sign-in and admission path can be demonstrated on the exact Mac/runtime. It remains disabled and must not block the post-meeting artifact workflow.
6. Retain CAPTURE_ONLY. No participant-triggered ChatGPT Go inference, speech, automatic replies, meeting invitations, guest fallback, lobby bypass or external report sharing.
7. Do not modify the founder's existing Vexa Lite/Whisper containers, volumes, Docker networks, profiles, databases, caches or local files as part of this pivot. No cleanup, migration, rebuild or restart without separate explicit authorization.

## Consequences

- The product must distinguish two capabilities in the UI and reports:
  - **Post-meeting artifact import** — supported Meet REST API workflow, subject to organizer/participant access, transcript availability and OAuth scope.
  - **Live bot capture** — blocked until a supported non-evasive join/media route passes Mac end-to-end acceptance.
- Post-meeting import cannot satisfy requirements that depend on real-time intervention, live note prompts, participant-facing conversation or live host handover.
- Meet transcript artifacts are not guaranteed to exist for every meeting. The workflow must report "not available" distinctly from "empty transcript" and "permission denied".
- Transcript entries may be available only for a limited retention window (Google documents 30 days); the application should import them promptly after the meeting and apply local retention controls.
- This decision does not authorize broader OAuth scopes, cloud processing, paid services, new storage, or changes to the founder's budget constraints.

## Acceptance criteria

- Automated browser provisioning is marked blocked and no longer presented as a repeatable next step.
- No prohibited stealth, fingerprint spoofing, automation masking, fake-media or permission-bypass behavior exists in the patched Vexa source or Quantum-AI scripts.
- A typed Meet REST post-meeting artifact adapter has tests for pagination, transcript absence, permission denial, expired credentials, duplicate entries, malformed timestamps, participant identity variants and the 30-day availability boundary.
- The adapter uses the exact delegated meeting occurrence and verified meeting-space/conference identity; it cannot fetch arbitrary meetings from untrusted transcript text or email links.
- Imported entries pass through the existing transcript evidence normalization and consent/policy gates; participant labels are not treated as speaker attribution unless independently verified.
- No live capture or client-readiness claim is made from REST artifact tests.
- Live Vexa remains disabled until the non-evasive browser route and actual Meet admission/transcription are verified on the founder's Mac.

## Official references

- Google Meet REST API overview: https://developers.google.com/workspace/meet/api/guides/overview
- Google Meet REST API reference: https://developers.google.com/workspace/meet/api/reference/rest/v2
- Google Meet transcript entries list: https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords.transcripts.entries/list
- Google Meet Media API overview: https://developers.google.com/workspace/meet/media-api/guides/overview
- Google Workspace release notes (2026-10-28 Meet Media API deprecation and 2027-01-15 endpoint shutdown): https://developers.google.com/workspace/release-notes


## Organizer-access limitation — verified against current Google REST documentation

The `conferenceRecords.list` method returns conference records only for meetings where the authenticated user is the meeting organizer. Therefore, this importer is not guaranteed to work for a founder who merely joined a client- or partner-organized meeting as an invitee. A missing record in that case is an access limitation, not proof that no meeting or transcript exists. Do not broaden OAuth scopes or attempt alternate identity/session access to bypass this boundary. Founder Mac acceptance must include an organizer-owned event; invitee-only access remains unsupported unless Google documents and grants a supported route.
