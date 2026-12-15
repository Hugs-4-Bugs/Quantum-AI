# macOS audio host and local TTS

Status: code implemented; optional dependency and real device/meeting routing unverified.

## Implemented code

- Optional `sounddevice`/PortAudio mono PCM16LE duplex host with explicit input/output device selection.
- Existing `AudioDuplexController` processes synchronized microphone and far-end frames; speech-start flushes queued output.
- Bounded playback and cleaned-microphone queues; DSP/device faults silence output and surface a host fault.
- Offline speech synthesis through macOS `say` and `afconvert`.
- `MacOSAudioHost.enqueue_speech()` synthesizes and queues TTS through the live duplex path so the existing AEC/VAD/barge-in controller can interrupt it.
- Output-only PCM playback helper for explicit local speech playback without opening a microphone.
- No device opens until the operator explicitly calls `MacOSAudioHost.start()`; the output-only helper opens only the selected output stream.

## Install and inspect

```bash
python -m pip install -e '.[audio]'
quantum-ai audio devices
quantum-ai audio speak --text "Hello. I am Quantum-AI."
```

The `audio` extra is optional. Normal installation does not install audio dependencies or request microphone permission. macOS may prompt for microphone permission when the duplex host is explicitly started.

## Device and meeting routing

Device indexes can change after hardware reconnects. Inspect them immediately before use. Select the intended physical microphone and output explicitly in the host configuration.

**Local playback is not automatically Google Meet injection.** To make generated speech audible to Meet participants, an operator must configure a trusted virtual loopback audio device, select it as Quantum-AI's output, and select its corresponding input as the Meet microphone. This repository does not install system drivers or modify Meet settings.

## Candidate virtual loopback validation

After installing a trusted macOS loopback driver such as BlackHole 2ch, inspect
devices and validate that the selected route exposes both input and output:

```bash
quantum-ai audio devices
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX
quantum-ai audio speak --device OUTPUT_INDEX --text "Quantum-AI routing test."
```

Select the same virtual device as the Google Meet microphone. This is only a
device-presence/configuration check. A second consenting participant must confirm
that the test phrase is audible and free of echo. The route checker does not
control the Meet UI or prove remote audibility.

## Verification boundary

Unit tests cover deterministic validation only. Real microphone permission, device selection, sample-rate behavior, queue latency, acoustic echo, interruption, device loss and audibility in a consenting Meet test remain manual acceptance tests. A mixed microphone channel cannot reliably identify multiple speakers; speaker attribution remains unverified unless supplied by a validated separated-track source.


## Local virtual-loopback round-trip diagnostic

After manually installing/approving a virtual device, run:

```bash
quantum-ai audio devices --json
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX
quantum-ai audio loopback-test --output-device OUTPUT_INDEX --input-device INPUT_INDEX --seconds 2
```

The round-trip test opens only the explicitly chosen input/output endpoints, sends a low-amplitude local 440 Hz test tone and measures whether usable samples return. It is a local device-path test only; it does not connect to Google Meet or prove a remote participant can hear it. The command is opt-in and runs only when invoked. It does not change system routing or install drivers.
