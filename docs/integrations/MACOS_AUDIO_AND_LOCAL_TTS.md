# macOS audio I/O and local TTS

## What is implemented

- Optional microphone capture through the `sounddevice` PortAudio adapter.
- PCM16LE speaker playback with device selection and an abort callback.
- Local text-to-speech through macOS `say` and `afconvert`; no hosted API, model download, key, or paid service.
- The audio host exposes the stop callback needed by `AudioDuplexController`.

## Install and inspect (manual, after repository pull)

The audio extra is optional and does not install during normal package setup:

```bash
python -m pip install -e '.[audio]'
quantum-ai audio devices
```

macOS may prompt for microphone permission the first time capture starts. Grant it only to the terminal/application you intend to use. Device indexes can change after reconnecting hardware; inspect the list immediately before selecting an index.

## Local TTS

The built-in macOS speech engine is used:

```bash
say -v '?'
```

The Python API is `MacOSSpeech().synthesize(text)` for PCM16LE generation and `MacOSSpeech().speak(text, device=N)` for local playback. Synthesis writes temporary files under a private temporary directory and removes them when finished. The implementation does not save transcripts or speech output persistently.

## Routing into a meeting

**Local speaker playback is not Google Meet injection.** To route generated speech into a meeting, the operator must install/configure a trusted virtual audio device, select that device as Quantum-AI's output, and select its corresponding input as the Google Meet microphone. This repository does not install a kernel/system audio driver or silently change Meet settings.

Before any real meeting use, test the loopback route in a private test call, verify echo/feedback, latency, sample-rate compatibility, and stop behavior. Never enable recording or transcription without disclosure and consent.

## Known boundaries

- Device discovery/capture/playback and local TTS are code-level implementations; they are not verified on a physical Mac in CI.
- The audio adapter does not provide speaker diarization. One mixed microphone channel cannot reliably identify multiple speakers. Vexa's transcript speaker labels remain unverified.
- `AudioDuplexController` can call the audio host's stop callback, but no production real-time pipeline currently connects microphone frames, far-end reference frames, VAD/AEC, TTS chunks, and Meet's virtual microphone.
- Lobby admission remains a separate authenticated host UI integration.
