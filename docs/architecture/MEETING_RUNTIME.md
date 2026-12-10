# Meeting Runtime Orchestration

Status: deterministic lifecycle and turn-control primitives added; live media integration remains unverified.

## Lifecycle
- Created → disclosure → awaiting consent → active.
- Only explicit granted consent enables capture.
- Denial or withdrawal disables capture and speech and stops the runtime.
- Founder absence during an active session requests handover and disables AI speech.
- Founder must be detected and explicitly accept handover before founder-control state.
- Founder must explicitly return control before AI control resumes.

## Inference restriction
Participant transcript text is third-party activity. Participant-triggered ChatGPT-plan inference remains blocked by default. Do not enable the constructor gate unless written provider authorization for this exact workflow is obtained and recorded in a superseding ADR. Founder delegation and participant consent do not override provider terms.

## Turn control
TurnManager deduplicates segment IDs, ignores partial segments, gives founder speech priority, and signals participant barge-in while AI is marked speaking. This is transcript-level logic only. It is not acoustic voice activity detection, echo cancellation, audio mixing, or actual TTS cancellation.

## Not implemented or verified
- Live audio capture and speaker diarization.
- Vexa transcript schema integration and event polling.
- Speech synthesis and meeting audio injection.
- Acoustic barge-in, echo cancellation, and low-latency turn timing.
- Reliable founder identity/presence detection.
- Transcript-to-report ingestion and DOCX/PDF export.
- Platform-specific join, lobby, and consent UX.

Do not describe the system as an autonomous meeting agent or client-ready until end-to-end tests prove all critical paths.
