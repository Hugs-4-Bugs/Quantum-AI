# Acoustic media primitives

Status: dependency-free DSP building blocks implemented; not integrated with a live meeting media stream.

## Implemented
- PCM16LE mono conversion and validation.
- Frame RMS adaptive VAD with hysteresis and configurable hangover.
- NLMS adaptive echo cancellation using the exact far-end playback reference and simultaneous microphone input.
- Double-talk guard freezes coefficient adaptation when near-end residual is large.
- Unit tests for VAD transitions, malformed frames, NLMS echo attenuation and invalid inputs.

## Critical integration requirements
- VAD expects 5–100ms mono PCM16LE frames; microphone capture is not implemented.
- NLMS AEC requires time-aligned microphone and far-end playback samples. It cannot cancel echo without the actual output reference and device-latency alignment.
- These primitives are not equivalent to WebRTC AEC3, neural VAD or production full-duplex audio processing. Room acoustics, clipping, Bluetooth latency, resampling, stereo routing and double-talk must be tested on the target Mac and meeting route.
- A VAD speech-start event can signal a caller to stop TTS, but no TTS engine, media output route or cancellation transport is provided here.
- Do not enable live speech or claim production echo cancellation until integrated and measured in a real consented call.
