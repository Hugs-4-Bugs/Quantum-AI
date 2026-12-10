# One-command capture-only session

The foreground CLI composes the consent gate, exact-meeting delegation, Vexa bot join, transcript polling, evidence buffer, stop and private DOCX/PDF export.

Prerequisites:
- Self-hosted Vexa running on loopback; default gateway http://127.0.0.1:18056.
- Vexa API key stored with quantum-ai vexa configure-key.
- Local/self-hosted zero-cost transcription backend configured in Vexa; no hosted or paid endpoint.
- Report extras installed in the project venv.
- A meeting already exists; Quantum-AI does not schedule or invite.

Run:
    quantum-ai meeting capture --meeting-url "https://meet.google.com/abc-defg-hij" --meeting-title "Client discovery" --meeting-started-at "2026-12-10T10:00:00+05:30" --duration-minutes 60 --poll-interval-seconds 3 --output "./meeting-report.pdf" --format pdf

The command displays the disclosure and requires YES only after the operator has read it aloud, obtained required participant consent, and verified local zero-cost transcription. If any participant refuses or withdraws consent, stop the process immediately.

The bot's admission to the Meet lobby remains a host/UI action. The command requests bot join and asks the operator to confirm admission; it cannot admit lobby guests through the read-only Meet API.

Safety:
- CAPTURE_ONLY: no ChatGPT Go inference, model call, AI speech, participant reply or autonomous commitment.
- Requests Vexa transcription and explicitly disables audio recording.
- Uses supplied timezone-aware meeting start to anchor transcript offsets.
- Polls in the foreground; Ctrl+C requests remote bot stop.
- Exports a private evidence-preserving founder report; it does not infer decisions/owners/deadlines or send/share the report.
- Existing output paths are not overwritten.

Limitations:
- Operator attestation is not an independent consent detector.
- Vexa stores transcript records according to local retention configuration; configure retention/deletion before use.
- Vexa requires configured STT. Live Vexa, STT, Meet and real-consent validation remain manual acceptance gates.
