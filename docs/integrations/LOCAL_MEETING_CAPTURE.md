# Local Google Meet capture — optional experiment only

> **Superseded as the primary product path by ADR-0031.** The founder does not want Vexa Desktop as the Quantum-AI meeting solution. Do not use this runbook as a substitute for the AI Meeting Representative, and do not ask the founder to install/configure the separate recorder for product acceptance. This document describes optional legacy/internal capture code only.


Status: PROPOSED INTEGRATION / founder-Mac acceptance required.

## Why this path exists

Google rejected the project's Playwright-controlled browser sign-in with
"This browser or app may not be secure." The accepted ADR-0026 prohibits
automated-browser security workarounds. This workflow does not open a Google
login page through Playwright and does not send a bot into the meeting.

Instead, the founder joins Google Meet manually in the normal Chrome browser.
Vexa Desktop (MIT OR Apache-2.0, upstream: https://github.com/Vexa-ai/vexa-desktop)
captures the Mac's microphone and selected system audio through native macOS
audio APIs, then sends audio chunks to the transcription endpoint configured
in its Settings. Its local SQLite database stores the transcript and local WAV
files. Quantum-AI imports a completed session read-only and produces a private
founder-review report.

This is a local recorder, not an invisible attendee. Before recording, the
founder must disclose the recording/transcription and obtain the required
consent from every participant. Stop capture immediately on refusal or
withdrawal.

## Components and boundaries

- Google Meet: joined manually by the founder in normal Chrome.
- Capture: Vexa Desktop using microphone + ScreenCaptureKit system audio.
- Transcription: the endpoint explicitly configured in Vexa Desktop. For the
  founder's existing local Vexa Whisper deployment, the host-published endpoint
  is expected to be http://127.0.0.1:8083; verify that it exposes
  POST /v1/audio/transcriptions before use. Do not point this workflow at a
  hosted endpoint when local-only operation is required.
- Local transcript database:
  ~/Library/Application Support/ai.vexa.granola/granola.db.
- Quantum-AI: reads the selected completed session in SQLite read-only mode,
  verifies the exact founder-delegated Calendar event again through Google
  OAuth, and creates private JSON/PDF/DOCX founder-review artifacts.
- No Google browser session is provisioned, no bot joins, no guest fallback,
  no stealth/fingerprint changes, no email is sent, and Calendar is not changed.

Vexa Desktop is an upstream MVP, not yet a maintained Quantum-AI subproject.
The integration deliberately treats its transcript as unverified evidence.
The microphone and system-audio channels are source types, not participant
identity. Individual speakers must not be inferred from these channels.

## Build Vexa Desktop on macOS

Vexa Desktop does not currently publish a signed macOS release in its
repository; build it from reviewed source instead. Quantum-AI provides a
builder pinned to upstream commit
1dfc9dad32ea5b5148a56df1f0eb0f04bd64d9f3:

    cd "$HOME/Downloads/Quantum-AI"
    bash scripts/build-vexa-desktop-macos.sh

The script checks macOS, Rust, Node 18+, npm and Xcode Command Line Tools. It
clones into ~/.local/share/quantum-ai/vexa-desktop, refuses to overwrite an
existing nonmatching or dirty checkout, verifies the pinned commit, runs
npm ci, and builds with ScreenCaptureKit enabled. It does not launch the
application or open the microphone/screen capture permissions. Review the
generated .app/.dmg under src-tauri/target/release/bundle/ before installation.

On first recording, macOS requests Screen & System Audio Recording and
Microphone permissions. Grant those permissions intentionally.

## Configure Vexa Desktop

Before building the desktop app, verify the Whisper container exposes the
exact transcription API. The probe synthesizes a short phrase locally using
macOS `say`, sends only that synthetic WAV to loopback, and requires a
non-empty JSON transcript:

    cd "$HOME/Downloads/Quantum-AI"
    .venv/bin/python scripts/check-local-whisper-transcription.py

If your local transcription service requires authentication, use the hidden
prompt:

    .venv/bin/python scripts/check-local-whisper-transcription.py --prompt-token

The helper refuses non-loopback hosts. It never reads a microphone, meeting,
recording or user transcript. A passing `/health` endpoint alone does not meet
this gate; this synthetic POST probe must pass first.

Quit Vexa Desktop, then configure its local settings using the Quantum-AI helper:

    cd "$HOME/Downloads/Quantum-AI"
    .venv/bin/python scripts/configure-vexa-desktop-local.py

This sets the endpoint to http://127.0.0.1:8083, enables microphone and
system audio, and disables screen-frame capture and the optional diarization
sidecar. It preserves the existing API token and unrelated settings without
printing them. Open Vexa Desktop Settings and review the token: clear it if it
belongs to a hosted service; enter a token only if your local endpoint requires
one. The app stores its settings locally, so do not put hosted credentials
there. Do not enable optional Claude processing, screen-frame capture or
diarization for this workflow.

In Vexa Desktop Settings, leave Language empty for automatic detection unless
you have a specific language requirement.

Before a meeting, verify the configured endpoint is loopback-only and responds
to the Vexa transcription contract. A healthy /health response alone is not
proof that /v1/audio/transcriptions accepts audio.

## Import a completed session into Quantum-AI

After the recording has stopped and the Vexa Desktop UI shows finalized
transcript segments:

    cd "$HOME/Downloads/Quantum-AI"
    .venv/bin/python scripts/import-vexa-desktop-session.py list

    .venv/bin/python scripts/import-vexa-desktop-session.py import \
      --session-id "EXACT_SESSION_ID" \
      --event-id "EXACT_GOOGLE_CALENDAR_EVENT_ID" \
      --consent-confirmed

The import requires:
- An existing, completed Vexa Desktop session with finalized transcript rows.
- An exact primary Google Calendar event in the founder's attendance delegation
  store.
- The current Google OAuth identity from macOS Keychain.
- A fresh Google Calendar re-fetch confirming that the event still exists,
  remains confirmed and matches the delegated Meet link/time.
- Explicit consent confirmation.

The importer opens the Vexa Desktop database in SQLite read-only mode. It
does not copy, delete, update or chmod that database, does not copy WAV audio,
and refuses incomplete sessions, unknown sources, malformed timestamps,
oversized data and sessions outside the exact delegated event window. Existing
JSON outputs are never overwritten. PDF/DOCX exports use Quantum-AI's private
report exporter.

## What the workflow does and does not prove

It can provide a live transcript in Vexa Desktop while the founder is manually
in the meeting, then create a Quantum-AI report after the recording is stopped.

It does not make Quantum-AI a Google Meet participant, does not admit other
participants, does not provide bot presence, does not verify speaker identity,
does not speak to participants, and does not enable participant-triggered
ChatGPT Go inference. Live audio capture, local STT compatibility, microphone
and ScreenCaptureKit permissions, echo/latency, transcript quality and report
acceptance all require a real, disclosed and consented founder-Mac test.

Keep CAPTURE_ONLY. No client pilot until the founder has completed the live
acceptance checklist and explicitly approved it.
