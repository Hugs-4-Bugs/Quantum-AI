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
