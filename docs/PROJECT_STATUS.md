# Project Status & Capability Ledger

Last updated: 2026-12-10

Overall status: FOUNDATION + CONSENTED EVIDENCE INGESTION IMPLEMENTED. Not client-ready.

## Capability ledger
| Capability | Status | Evidence / blocker |
|---|---|---|
| Product requirements, architecture, threat boundaries | DOCUMENTED | PRODUCT_REQUIREMENTS.md, SYSTEM_ARCHITECTURE.md, AGENTS.md |
| Founder-delegated role and meeting playbook | DOCUMENTED | REPRESENTATIVE_OPERATING_PLAYBOOK.md |
| SIWC OAuth callback, issuer, ID-token and vault storage | IMPLEMENTED / LOCAL ACCOUNT VERIFIED | Founder completed local login; plan-use scope granted; no inference request yet |
| Go inference entitlement and actual Responses request | UNVERIFIED / BLOCKED | Scope grant is not proof of Go entitlement; exact client-meeting use remains blocked by ADR-0008 |
| Meeting lifecycle, disclosure, consent, withdrawal, handover, commitment gate | IMPLEMENTED / UNIT-TESTED | meeting_runtime.py |
| Lobby admission and participant-side verification | POLICY IMPLEMENTED / UNIT-TESTED | No live Meet lobby UI integration |
| Google Meet join/leave adapter | IMPLEMENTED / UNVERIFIED | Local Vexa adapter; service not installed or live-tested |
| Transcript evidence ingestion | IMPLEMENTED / CI-TESTED | PR #12, run #126; normalized final segments, consent gate, dedupe, explicit speaker mapping, timestamps, bounded in-memory evidence, withdrawal purge |
| Vexa REST transcript bridge | IMPLEMENTED / CI-PASSED (PR #15, run #132) | `vexa_transcript.py` validates meeting identity and documented segment shape, ingests completed segments only, anchors relative offsets to aware meeting start, deduplicates snapshots, labels diarization unverified; live service unverified |
| Local macOS duplex audio host | IMPLEMENTED / UNIT-TESTS ADDED; HARDWARE UNVERIFIED | Existing `macos_audio.py` host connects synchronized mic/far-end PCM frames to AEC/VAD and bounded speaker queue; explicit start/stop; no live hardware test |
| Natural conversational reasoning | BLOCKED | No compliant inference authorization for client-triggered speech |
| Local macOS TTS | IMPLEMENTED / UNIT-TESTS ADDED; MAC UNVERIFIED | Existing `MacOSSayTTS` uses built-in `say` + `afconvert`; explicit local playback helper added; no model/API |\n| TTS injection into Google Meet | NOT IMPLEMENTED / MANUAL ROUTE REQUIRED | Requires a configured virtual loopback device and verified Meet microphone selection; no direct Meet media injection API |\n| Live speaker diarization | NOT IMPLEMENTED | Mixed-channel audio cannot reliably identify speakers; source-separated/validated diarization remains required |
| Acoustic VAD / NLMS echo primitives | IMPLEMENTED / UNIT-TESTED | `acoustics.py`: PCM16LE frame validation, adaptive RMS VAD with hangover, NLMS echo cancellation with double-talk guard |\n| Frame-level duplex barge-in controller | IMPLEMENTED / UNIT-TESTED IN PR | `audio_duplex.py` and existing `MacOSAudioHost` compose synchronized mic/far-end frames, AEC -> VAD, bounded playback queue flush on speech-start; physical device and loopback validation pending |\n| Local full-duplex barge-in pipeline | IMPLEMENTED / HARDWARE UNVERIFIED | `MacOSAudioHost` routes mic/far-end frames through AEC/VAD, queues local TTS and flushes output on speech-start; physical device and Meet loopback tests pending |
| Founder presence identity monitor | IMPLEMENTED / UNIT-TESTED | `founder_presence.py` matches exact signed-in Google user resource ID and active participant state with consecutive-sample debounce |\n| Google Meet read-only participant API | IMPLEMENTED / UNIT-TESTED IN PR | `google_meet_participants.py` performs bounded HTTPS pagination using an injected Google OAuth token provider and feeds the identity monitor; no OAuth/token lifecycle or live account verification |
| Evidence-backed report export | IMPLEMENTED / UNIT-TESTED | DOCX/PDF from validated JSON; automatic live transcript-to-report not integrated |
| Meeting capture supervisor | IMPLEMENTED / UNIT-TESTED IN PR | `meeting_supervisor.py` gates join on runtime consent, explicitly polls Vexa, stops remote bot, fail-closes/purges on errors, retains evidence only on normal stop and builds founder report draft |\n| Evidence-to-report draft builder | IMPLEMENTED / UNIT-TESTED | `evidence_report.py` preserves transcript lines, timestamps, explicit speaker labels and evidence refs; no semantic claims are invented; active consent required |\n| Supervisor-to-DOCX/PDF export | IMPLEMENTED / UNIT-TESTED IN PR | Founder-invoked `export_founder_report` builds report from stopped consented capture and passes it to private atomic exporter; never sends/shares report |
| Client deployment | BLOCKED | Critical integration and end-to-end gates not passed |

## Founder constraints
- ₹0 incremental spend; no API billing, paid services, VPS, paid meeting minutes, other models, local models, Ollama, OMLX or model routers.
- ChatGPT Go is sole intended reasoning brain, only where official plan eligibility and exact use are authorized.
- No meeting creation/scheduling/invites or automatic follow-up emails.
- No changes to existing Paragonel $1B Goal automation.
- Preserve local data, caches, model assets and databases.
- AI identity must be disclosed; no impersonation; consent before capture; withdrawal stops capture and purges in-memory evidence.
- Founder approval required for pricing, scope, dates, SLAs, legal/financial commitments, hiring decisions and spend.
- Client deployment only after end-to-end verification and explicit founder approval.

## Durable project memory
Authoritative sources: AGENTS.md, PRODUCT_REQUIREMENTS.md, SYSTEM_ARCHITECTURE.md, CONTEXT_AND_MEMORY.md, DECISION_LOG.md, ADRs, and REPRESENTATIVE_OPERATING_PLAYBOOK.md. Update these after every material decision.

## Latest implementation batch — PR pending\n- Added `evidence_report.build_report_draft`: consent-gated, evidence-linked, deterministic draft generation from in-memory transcript segments. It intentionally does not infer decisions or commitments.\n- Added unit tests for evidence references, no-inference behavior, consent withdrawal and timestamp validation.\n- Added `docs/REPORT_PIPELINE.md`.\n- This remains disconnected from Vexa/live meeting capture and does not make reports automatic.\n\n## Next sequence
1. Founder pulls PR #12 merge and runs the complete local suite.
2. Pin and validate a zero-cost, local-only transcription path; do not install containers or large dependencies until fresh disk/RAM/daemon check and explicit approval.
3. Build a Vexa adapter only against an observed/pinned transcript contract; test join, leave, reconnect and consent stop.
4. Resolve written OpenAI authorization before any client-triggered SIWC inference.
5. Evaluate lawful, zero-cost speech output; otherwise keep speech disabled.
6. Implement founder presence only using explicit, reliable platform identity signals; no voiceprint guessing.
7. End-to-end test in a founder-controlled meeting with consenting test participants.
8. Client pilot only after all gates pass and founder signs off.


## Google OAuth and conference discovery batch — PR pending
- Added Google installed-app OAuth authorization-code + PKCE flow with loopback callback, state validation, offline refresh token, and OS keychain storage.
- Added refresh-token provider; access tokens refresh on demand and are not printed.
- Added Google Meet space lookup by meeting-code alias and active conference-record resolution, with exact-one-active-record fail-closed behavior.
- Added CLI commands: `quantum-ai google auth-login`, `quantum-ai google resolve --meeting-url ...`, and `quantum-ai google auth-logout`.
- Added mocked HTTP tests and `docs/integrations/GOOGLE_OAUTH_AND_CONFERENCE_DISCOVERY.md`.
- Live OAuth and API access remain unverified; Google Cloud Desktop OAuth client and consent-screen setup are founder prerequisites. This integration is read-only and does not operate lobby or media.


## Capture-only policy split — PR #24
- Added MeetingMode.CAPTURE_ONLY. It allows consented, explicitly delegated capture/reporting without ChatGPT Go inference authorization.
- FULL_DELEGATION and LATE_ARRIVAL_COVER still require the ChatGPT Go inference readiness gate. NOTES_ONLY still cannot join.
- Capture-only mode does not grant model inference, speech, participant response, or external action authority. It is a transcript/report path only.
- Local Vexa deployment and live capture verification remain pending; this change is policy/unit-tested only.


## Foreground capture-only CLI — PR #25
- Added quantum-ai meeting capture with exact meeting URL, title, timezone-aware start, bounded duration/poll interval and private DOCX/PDF output.
- Requires operator attestation after reading disclosure aloud, obtaining required participant consent and verifying local zero-cost transcription.
- Creates CAPTURE_ONLY delegation; no Go inference, model call, AI speech, participant response or commitment.
- Joins through loopback-only Vexa client, polls synchronously, stops on Ctrl+C/failure and exports founder-review evidence report.
- Lobby admission remains manual host/UI action; live Vexa/STT/Meet validation remains pending.
