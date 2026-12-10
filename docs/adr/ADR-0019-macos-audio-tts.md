# ADR-0019: Optional macOS audio I/O and offline speech synthesis

- Status: ACCEPTED FOR CODE-LEVEL IMPLEMENTATION
- Date: 2026-12-10

## Context

Quantum-AI needs a local microphone/speaker boundary and a zero-incremental-cost speech synthesis path. The founder's constraints prohibit paid speech APIs, additional models and automatic installation of large services. A local audio driver and a meeting-platform media route are separate concerns.

## Decision

- Add an optional `sounddevice`/PortAudio adapter for explicit device enumeration, microphone frame capture and PCM16LE speaker playback.
- Add offline macOS speech synthesis using the operating system's built-in `say` and `afconvert` utilities.
- Keep audio dependencies optional; normal package installation must not request microphone access or install audio drivers.
- Expose a playback abort callback compatible with the existing duplex controller.
- Require operator-selected devices and manual validation of any virtual loopback route.
- Do not claim Google Meet injection, live duplex, speaker diarization or production acoustic cancellation from these local primitives.

## Consequences

The code can be installed and tested locally without a paid API or another model. macOS permissions, physical devices, a virtual loopback driver and Meet microphone selection remain operator setup and acceptance tests. Mixed-channel microphone input cannot establish speaker identity; diarization remains unimplemented until a validated source-separated provider is integrated.
