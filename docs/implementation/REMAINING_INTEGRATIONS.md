# Remaining integration work: acceptance plan

This PR tracks safe code-level completion and clearly separates code from founder-side
configuration and live acceptance.

## Implemented in this branch
- Read-only Hostinger IMAPS adapter using EXAMINE and BODY.PEEK, with strict size limits.
- Local deterministic email/attachment metadata extraction and resume-candidate hints.
- Speaker identity registry requiring founder confirmation or authenticated platform resource.
- Unit tests for the new pure/parser contracts.
- Setup and security documentation.

## Still requiring founder configuration
- Hostinger mailbox IMAP access and app password.
- Optional PDF/DOCX extraction packages.
- Google OAuth Desktop credentials and live OAuth/API test.
- Local Vexa + zero-cost STT deployment after Mac resource/egress review.
- Virtual audio device installation and explicit device selection.
- Google Meet host admission and a scheduled consenting test meeting.
- OpenAI written clarification and eligibility confirmation for participant-triggered Go inference.

## Explicit platform / provider boundaries
- Google Meet documented REST APIs do not expose waiting-room admit controls; keep manual host admission.
- Vexa stable self-hosted open-source interface is capture/transcription only; do not assume a speech injection endpoint.
- Local TTS playback is not Meet injection. A verified virtual loopback route is a manual host configuration and live test.
- Vexa speaker labels are diarization clusters, not identity. The registry does not infer a human from a display name.
- Do not bypass the ChatGPT plan-use gate through another model, API billing, proxy, batching, browser automation or credential reuse.
- Conversational AI remains fail-closed until written provider authorization and account eligibility are confirmed.

## Release gates
1. Unit tests pass on the PR head.
2. Hostinger IMAPS mock test passes; founder runs live read-only test.
3. Speaker mapping tests pass; live source-separated diarization remains unverified.
4. Audio loopback route is configured and tested on Mac; no code-only assertion of Meet audibility.
5. Manual host admission and participant consent are demonstrated in a real meeting.
6. Founder handover and explicit return-to-AI are demonstrated.
7. Report generation, retention, audit integrity, resource budget and shutdown are verified.
8. Founder approves pilot explicitly.
