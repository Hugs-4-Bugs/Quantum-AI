# Meeting Runtime Orchestration

Status: deterministic lifecycle, consent, handover and turn-control primitives implemented. Live conversational operation remains blocked.

## Lifecycle
- Created → disclosure → awaiting consent → active.
- Only explicit granted consent enables capture.
- Denial or withdrawal disables capture and speech and stops the runtime.
- Founder absence during an active session requests handover and disables AI speech.
- Founder must be detected from exact authenticated platform identity and explicitly accept handover.
- Founder must explicitly return control before AI control resumes.

## Inference restriction
Participant transcript text is third-party activity. Participant-triggered ChatGPT-plan inference remains blocked pending written provider authorization for this exact workflow and confirmation that the founder's Go plan is eligible. OAuth scope grant alone does not establish either. Do not route around this restriction through batching, proxying, relabeling or another model.

## Turn control and audio
Transcript-level turn control deduplicates segments and prioritizes founder speech. The optional macOS audio host provides PCM device I/O, AEC/VAD processing, offline system TTS and local playback cancellation. Hardware timing, acoustic echo quality, virtual loopback routing and Google Meet audibility remain unverified. Local TTS playback does not imply meeting injection.

## Transcript, attribution and reports
Vexa transcript snapshots are validated against the delegated meeting and only finalized segments are ingested under active consent. Speaker labels remain unverified. The deterministic report draft preserves transcript evidence and references; it does not infer decisions, commitments, owners or deadlines. Founder review and correction remain required.

## Not implemented or verified
- Google Meet waiting-room UI automation/admit action.
- Live speaker diarization remains unverified; a separate registry now supports only explicit founder-confirmed or authenticated-platform mappings.
- Participant-triggered inference and conversational response generation remain blocked: current SIWC terms prohibit another user's activity from triggering requests to the founder's plan.
- Actual Meet audio injection remains unverified; a candidate loopback device check is available, but a real Meet test is required.
- Full live session with real devices, Vexa, Google OAuth, participant consent, barge-in and report export.

Do not describe the system as an autonomous meeting representative or client-ready until all critical live acceptance gates pass.


## Participant identity, names and time-aware interaction (FR-69–FR-72)

- Reuse `SpeakerAttributionRegistry`; only authenticated platform participant resource IDs or explicit founder live confirmation can bind a diarization cluster to a person. Never infer identity from display-name similarity, voiceprints, accent, appearance or transcript claims.
- Use the confirmed display label consistently in Quantum-AI-owned participant context and evidence outputs. Google Meet controls its own native participant labels; Quantum-AI does not rewrite other participants' UI.
- `meeting_interaction.build_participant_greeting` formats a first-contact greeting using an explicit timezone-aware clock and the meeting's IANA timezone. Repeated arrivals do not trigger repeated greetings.
- The helper is deterministic and does not call an LLM or TTS. It re-evaluates the existing `evaluate_join` policy against the exact meeting-bound delegation and complete runtime readiness snapshot, including disclosure, active consent, zero-cost and official Go inference authorization. CAPTURE_ONLY and NOTES_ONLY remain unable to greet or speak.
- Conversational reasoning, adaptive follow-ups and spoken responses remain blocked until the official Go inference workflow is explicitly authorized and eligible. No alternate model, proxy, batching or workaround is permitted.


## FR-69/FR-70 identity provenance enforcement — 2026-12-15
- Free-form diarization label assignment is rejected; only a registry-confirmed `SpeakerIdentity` can introduce a person name.
- Verified participant context carries stable participant resource and attribution basis into founder reports.
- Dashboard data contract exposes a verified participant-context collection but must remain empty when no validated mapping source is attached.
- Live roster-to-speaker matching remains a separate founder-confirmed acceptance gate.


## FR-70 report-export provenance correction — 2026-12-15
- DOCX/PDF export now renders the `MeetingReport.participant_context` collection through the shared section builder, matching Markdown output. Each row retains display label, participant resource reference and attribution basis.
- The JSON export importer deliberately does not accept a caller-supplied `participant_context` field: imported JSON cannot self-assert verified identity provenance. Verified context must originate from the consent-gated evidence pipeline and trusted speaker registry.
- Added a regression test for the shared DOCX/PDF section data. CI pending; no live transcript or client acceptance is implied.


## Live platform roster during capture
- `MeetingRosterReader` uses the approved Google OAuth token vault and active Meet conference record. It performs bounded read-only roster polling only after capture has started under explicit operator consent.
- The terminal shows sanitized platform display labels and signed-in identity kind; polling refreshes approximately every 15 seconds. Roster API failure is non-fatal to transcript capture and is reported clearly.
- Platform roster metadata is carried into a distinct founder-report section. It is never merged into diarization speaker labels; an authenticated roster user ID does not identify which diarization cluster spoke.
- CAPTURE_ONLY remains silent; this does not activate greetings, inference or TTS.



## Ephemeral live roster presentation
- The capture process shares a sanitized roster snapshot with the local dashboard using an owner-private ephemeral file. The file excludes OAuth tokens, Google resource identifiers and transcript text.
- The dashboard polls a dedicated loopback endpoint; the panel is separate from registry-backed speaker attribution. Capture stop clears the file; the dashboard expires stale snapshots after 45 seconds.
