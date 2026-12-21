# ADR-0030: Local system-audio capture as the Google Meet runtime fallback

> **Superseded for the product path by ADR-0031.** Do not ask the founder to install, build, configure or use Vexa Desktop as a substitute for the Quantum-AI meeting representative. Retain this implementation only as an optional internal recorder experiment; it does not satisfy join, lobby, live conversation, speech or handover requirements.


- Status: SUPERSEDED AS PRIMARY PRODUCT PATH (2026-12-21); retained only as an optional internal recorder experiment
- Date: 2026-12-20
- Builds on: ADR-0017 (CAPTURE_ONLY), ADR-0025 (authenticated Vexa join compliance), ADR-0026 (Google Meet supported artifact path)
- Superseded by: ADR-0031. This recorder is not the Quantum-AI AI Meeting Representative and is not a release or acceptance target.

## Context

The founder's Playwright-controlled Google sign-in was explicitly rejected by Google with
"This browser or app may not be secure." ADR-0026 prohibits browser-evasion, fingerprint
spoofing, cookie copying, guest fallback and retries intended to defeat that platform check.
The authenticated Vexa browser-bot route therefore remains BLOCKED.

The founder still needs a practical way to capture a disclosed and consented Google Meet
conversation without relying on a browser bot. Vexa Desktop is an open-source Tauri
application that captures the local microphone and macOS system audio using ScreenCaptureKit,
chunks the audio and sends WAV segments to an OpenAI-compatible transcription endpoint. It
stores sessions and transcript segments in a local SQLite database and WAV files.

## Decision

1. Support a separate LOCAL_SYSTEM_AUDIO_CAPTURE evaluation mode:
   - The founder joins Google Meet manually in the ordinary, user-controlled browser.
   - The founder explicitly discloses local audio recording/transcription and obtains all
     required participant consent before starting capture.
   - Vexa Desktop captures the selected Mac microphone and system audio with native
     ScreenCaptureKit; the application does not automate Google sign-in, join as a bot,
     manipulate browser identity or interact with the meeting UI.
   - Audio is sent only to the explicit loopback Whisper endpoint configured by the founder.
     This workflow must not silently fall back to hosted transcription or other paid services.
2. The first integration target is Vexa Desktop pinned to source commit
   1dfc9dad32ea5b5148a56df1f0eb0f04bd64d9f3. Its upstream license is MIT OR Apache-2.0.
   Treat it as a third-party MVP dependency, not as a supported upstream Quantum-AI component.
3. Quantum-AI imports only a founder-selected completed local session. Its SQLite adapter
   opens the app database in read-only mode and does not modify, copy or delete the session
   database or WAV recordings.
4. Import requires:
   - explicit consent-confirmed;
   - the current approved Google OAuth identity from the existing OS credential vault;
   - an exact founder-delegated primary Calendar event;
   - fresh read-only Google Calendar revalidation of the event status, meeting URL and time;
   - a local recording timestamp within the exact delegated event window.
5. The report pipeline labels all transcript participants as Unverified speaker. The recorder's
   mic and system channels are audio-source types, not verified participant IDs.
   No diarization-based identity inference, decisions, commitments, owners or action items are
   fabricated.
6. The report is founder-private JSON/PDF/DOCX. Nothing is emailed, shared externally or
   written back to Calendar.
7. CAPTURE_ONLY remains mandatory. Quantum-AI does not speak, answer questions, negotiate,
   trigger participant-originated ChatGPT Go inference, click Admit, or claim it joined as an AI
   attendee.
8. The authenticated Vexa browser-bot path remains separately BLOCKED by ADR-0026. This ADR
   does not reauthorize profile provisioning, Playwright Google sign-in, browser evasion or
   anonymous/guest joining.

## Data and privacy boundaries

- Vexa Desktop stores its database and WAV files under its own OS application-data directory.
  The database may contain sensitive transcript and session metadata; the WAV files contain
  raw microphone/system audio.
- Vexa Desktop settings may store its transcription API token. The workflow must use only a
  local endpoint/token and must not put hosted credentials in that settings file.
- Quantum-AI reads the SQLite DB in mode=ro with PRAGMA query_only=ON, bounds rows/text,
  validates session state/timestamps/source channels, and writes a separate owner-private
  artifact without overwriting an existing output.
- The api_token value is never printed by the settings helper. Existing token values are
  preserved until the founder reviews and clears/replaces them intentionally.
- Do not capture video frames, screen frames, camera or other displays for this audio-only
  workflow. Disable optional diarization and optional Claude processing.
- Consent withdrawal requires the founder to stop recording immediately and follow the
  retention/deletion procedure for local audio and transcript data.

## Acceptance criteria

- Pinned Vexa Desktop macOS build succeeds with the ScreenCaptureKit feature enabled.
- Synthetic local speech probe proves the configured loopback endpoint accepts
  POST /v1/audio/transcriptions and returns non-empty JSON transcription.
- Screen & System Audio Recording and Microphone permissions are granted intentionally.
- A short internal Google Meet test is manually joined by the founder, disclosed and consented.
- Both microphone and system-audio sources are verified in the capture; transcript segments are
  finalized and persisted.
- Quantum-AI imports the selected session in read-only mode, freshly revalidates the exact
  Calendar event and creates private JSON/PDF/DOCX reports.
- Speaker labels remain unverified unless separately confirmed through a permitted source.
- Echo, latency, local Whisper quality, resource use, stop behavior, retention and deletion are
  checked on the founder's Mac.
- The founder explicitly approves the internal capture mode before any client use.

## Limitations

This mode is not a bot attendee and cannot provide bot presence, host admission, live platform
participant identity or remote speech injection. It is not equivalent to authenticated Vexa
bot capture or a live participant-facing assistant. The founder must remain present and join
manually. ScreenCaptureKit permission, endpoint compatibility and real audio capture are
hardware/platform acceptance gates; green code CI is not proof of those gates.
