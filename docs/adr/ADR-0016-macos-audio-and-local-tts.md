# ADR-0016: Optional macOS audio host and offline TTS

- Status: ACCEPTED FOR IMPLEMENTATION; DEVICE VALIDATION PENDING
- Date: 2026-12-10

## Context
PCM16LE VAD/AEC and frame-level cancellation exist, but device I/O and speech synthesis do not. Incremental spend must remain zero.

## Decision
Add opt-in PortAudio host through optional sounddevice and macOS built-in say plus afconvert for offline TTS. Device selection is explicit. No virtual driver is installed/configured by the application.

## Consequences
- Code can capture/output PCM16LE after the founder installs the optional extra and grants device permission.
- Virtual audio routing and Meet microphone selection remain manual.
- Device clocks, acoustics, monitoring and Meet media route require real validation.
- This does not establish live diarization or authorize participant-triggered inference.
